#!/usr/bin/env python3
"""Summarize Imputation Server 2 TSV sites files into a standalone HTML report.

Dependencies: pandas, numpy, matplotlib; PyYAML only with --config.
Example: python panel_report.py sites/*.sites.gz --config cloudgene.yaml -o report.html
"""
import argparse
import base64
import gzip
import html
import io
import re
import sys
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

REQUIRED = {'ID', 'CHROM', 'POS', 'REF', 'ALT'}
MISSING = {'', '.', 'NA', 'N/A', 'NAN', 'NULL', 'NONE'}
FREQ = re.compile(r'^(AAF|AF|MAF)(?:_(.+))?$')


def open_sites(path):
    with open(path, 'rb') as f:
        compressed = f.read(2) == b'\x1f\x8b'
    opener = gzip.open if compressed else open
    return opener(path, 'rt', encoding='utf-8-sig', newline='')


def read_header(handle, path):
    for line in handle:
        if not line.strip() or line.startswith('##'):
            continue
        columns = [c.strip().upper() for c in line.rstrip('\r\n').split('\t')]
        columns[0] = columns[0].lstrip('#')
        if not REQUIRED.issubset(columns):
            raise ValueError(f'{path}: expected tab-separated header with {sorted(REQUIRED)}')
        if len(set(columns)) != len(columns):
            raise ValueError(f'{path}: duplicate column names')
        return columns
    raise ValueError(f'{path}: no header found')


def frequency_columns(columns):
    """Canonicalize AF to AAF; prefer explicit AAF if both exist."""
    result = {}
    for col in columns:
        match = FREQ.fullmatch(col)
        if match:
            metric, population = match.groups()
            key = ('AAF' if metric == 'AF' else metric, population or 'ALL')
            if key not in result or metric == 'AAF':
                result[key] = col
    return result


def chrom_key(chrom):
    if chrom.isdecimal():
        return (0, int(chrom), chrom)
    if chrom in {'X', 'Y', 'XY', 'MT'}:
        return (1, ['X', 'Y', 'XY', 'MT'].index(chrom), chrom)
    return (2, 0, chrom)


def sample_metadata(config, override):
    populations = {}
    if config:
        import yaml
        with open(config, encoding='utf-8') as f:
            data = yaml.safe_load(f) or {}
        raw = data.get('properties', {}).get('populations', data.get('populations', []))
        if isinstance(raw, dict):
            raw = [dict(value, id=key) for key, value in raw.items() if isinstance(value, dict)]
        if not isinstance(raw, list):
            raise ValueError('Expected a list or mapping under properties.populations')
        for entry in raw:
            pop = str(entry.get('id', '')).upper()
            value = entry.get('samples')
            if pop and pop not in {'OFF', 'NONE'} and value is not None:
                n = int(value)
                if n >= 0:
                    populations[pop] = n
    # Population groups may overlap; never infer a total by adding them.
    total = override if override is not None else populations.get('ALL')
    return total, populations


def analyze(paths, bins, chunksize, snps_only_af):
    variants = Counter()
    snps = Counter()
    frequencies = {}
    for path in paths:
        print(f'Reading {path}', file=sys.stderr)
        with open_sites(path) as handle:
            columns = read_header(handle, path)
            cols = frequency_columns(columns)
            for key in cols:
                if key not in frequencies:
                    maximum = .5 if key[0] == 'MAF' else 1.
                    frequencies[key] = {'edges': np.linspace(0, maximum, bins + 1),
                                        'counts': np.zeros(bins, dtype=np.int64),
                                        'valid': 0, 'invalid': 0, 'zero': 0}
            usecols = ['CHROM', 'REF', 'ALT'] + list(cols.values())
            reader = pd.read_csv(handle, sep='\t', header=None, names=columns,
                                 usecols=usecols, dtype=str, keep_default_na=False,
                                 na_filter=False, chunksize=chunksize, on_bad_lines='error')
            for chunk in reader:
                chrom = (chunk.CHROM.str.strip().str.upper()
                         .str.replace(r'^CHR', '', regex=True).replace({'M': 'MT'}))
                if chrom.isin(MISSING).any():
                    raise ValueError(f'{path}: missing chromosome in data')
                ref = chunk.REF.str.upper()
                alt = chunk.ALT.str.upper()
                is_snp = ref.isin(list('ACGT')) & alt.isin(list('ACGT')) & (ref != alt)
                variants.update(chrom.value_counts().to_dict())
                snps.update(chrom[is_snp].value_counts().to_dict())
                for key, col in cols.items():
                    raw = chunk.loc[is_snp, col] if snps_only_af else chunk[col]
                    raw = raw.str.strip()
                    missing = raw.str.upper().isin(MISSING).to_numpy()
                    values = pd.to_numeric(raw, errors='coerce').to_numpy(dtype=float)
                    entry = frequencies[key]
                    maximum = entry['edges'][-1]
                    valid = np.isfinite(values) & (values >= 0) & (values <= maximum)
                    vals = values[valid]
                    entry['valid'] += int(valid.sum())
                    entry['invalid'] += int((~valid & ~missing).sum())
                    entry['zero'] += int((vals == 0).sum())
                    entry['counts'] += np.histogram(vals, bins=entry['edges'])[0]
    return variants, snps, frequencies


def esc(value):
    return html.escape(str(value))


def number(value):
    return f'{value:,}' if value is not None else 'Not available'


def image(fig, alt):
    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=140, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    encoded = base64.b64encode(buf.getvalue()).decode('ascii')
    return f'<img alt="{esc(alt)}" src="data:image/png;base64,{encoded}">'


def table(headers, rows):
    head = ''.join(f'<th>{esc(h)}</th>' for h in headers)
    body = ''.join('<tr>' + ''.join(f'<td>{esc(v)}</td>' for v in row) + '</tr>' for row in rows)
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def make_report(paths, variants, snps, frequencies, total_samples, populations, args):
    n_variants, n_snps = sum(variants.values()), sum(snps.values())
    denominator = n_snps if args.snps_only_af else n_variants
    chroms = sorted(variants, key=chrom_key)
    sample_source = ('manual --samples' if args.samples is not None else
                     'ALL in panel configuration' if total_samples is not None else
                     'no explicit total available')
    cards = [('Samples', number(total_samples)), ('Total SNPs', number(n_snps)),
             ('Chromosomes', number(len(chroms))), ('All variant records', number(n_variants)),
             ('Non-SNP records', number(n_variants - n_snps))]
    out = ['<!doctype html><html lang="en"><head><meta charset="utf-8">',
           '<meta name="viewport" content="width=device-width, initial-scale=1">',
           '<title>Reference panel report</title><style>',
           'body{font:15px system-ui,sans-serif;color:#203040;background:#f4f6f9;margin:0}main{max-width:1100px;margin:auto;padding:28px}h1{font-size:30px;margin-bottom:4px}h2{margin-top:32px}h3{margin:0 0 8px}.muted{color:#546577}.cards,.plots{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:14px}.card,section{background:white;border:1px solid #dce3eb;border-radius:10px;padding:18px}.value{font-size:26px;font-weight:650;margin-top:8px;overflow-wrap:anywhere}table{border-collapse:collapse;width:100%;background:white}th,td{text-align:right;padding:10px;border-bottom:1px solid #e4e9ef;white-space:nowrap}th:first-child,td:first-child{text-align:left}th{background:#e8eef5}.scroll{overflow-x:auto}img{width:100%;height:auto}details{margin-top:16px;overflow-wrap:anywhere}summary{cursor:pointer}p{line-height:1.55}.plots section{min-width:0}</style></head><body><main>',
           '<h1>Reference panel report</h1><p class="muted">Imputation Server sites analysis</p>',
           '<div class="cards">']
    for label, value in cards:
        out.append(f'<div class="card"><div class="muted">{esc(label)}</div><div class="value">{esc(value)}</div></div>')
    out.append(f'</div><p class="muted">Sample count source: {esc(sample_source)}. Chromosomes include all observed contigs. SNPs are biallelic single-base A/C/G/T substitutions. Counts are records, not deduplicated loci.</p>')
    if populations:
        out += ['<h2>Samples by population</h2>', table(['Population', 'Samples'], [(p, number(n)) for p, n in sorted(populations.items())]),
                '<p class="muted">Groups can overlap; population counts are not summed.</p>']
    out.append('<h2>SNPs per chromosome</h2>')
    if chroms:
        fig, ax = plt.subplots(figsize=(max(7, min(18, len(chroms) * .35)), 4))
        ax.bar(chroms, [snps[c] for c in chroms], color='#356b9b')
        ax.set(xlabel='Chromosome / contig', ylabel='SNP records')
        ax.ticklabel_format(axis='y', style='plain')
        ax.tick_params(axis='x', labelrotation=60 if len(chroms) > 15 else 0)
        ax.grid(axis='y', alpha=.2)
        fig.tight_layout()
        out.append(image(fig, 'SNP counts per chromosome'))
    out.append(table(['Chromosome', 'SNPs', 'All variants', 'Non-SNPs'], [(c, number(snps[c]), number(variants[c]), number(variants[c]-snps[c])) for c in chroms]))
    out.append('<h2>Allele frequency distributions</h2>')
    scope = 'biallelic SNP records only' if args.snps_only_af else 'all variant records'
    out.append(f'<p>Scope: {scope} ({number(denominator)}). AAF (alternate allele frequency) and MAF (minor allele frequency) are plotted separately. AF=0 is included. Missing and out-of-range values are excluded from histograms. Each chart uses {args.bins} equal-width bins; the last bin includes its upper endpoint.</p>')
    if not frequencies:
        out.append('<p>No AAF, AF or MAF columns found.</p>')
    else:
        rows = []
        for (metric, pop), entry in sorted(frequencies.items()):
            missing = denominator - entry['valid'] - entry['invalid']
            rows.append((pop, metric, number(entry['valid']), number(missing), number(entry['invalid']), number(entry['zero'])))
        out.append(table(['Population', 'Frequency', 'Valid', 'Missing', 'Invalid', 'AF = 0'], rows))
        for metric in ('AAF', 'MAF'):
            keys = sorted((k for k in frequencies if k[0] == metric), key=lambda k: (k[1] != 'ALL', k[1]))
            if not keys:
                continue
            out.append(f'<h3 style="margin-top:22px">{metric} histograms</h3><div class="plots">')
            # Same y-axis within a metric for comparable absolute counts.
            max_count = max(int(frequencies[k]['counts'].max()) for k in keys)
            for key in keys:
                entry = frequencies[key]
                fig, ax = plt.subplots(figsize=(5.4, 3.2))
                ax.stairs(entry['counts'], entry['edges'], fill=True, color='#356b9b', alpha=.85)
                ax.set(xlim=(0, entry['edges'][-1]), xlabel=metric, ylabel='Variant records')
                if args.log_y:
                    ax.set_yscale('symlog', linthresh=1)
                    ax.set_ylim(0, max(2, max_count * 1.15))
                else:
                    ax.set_ylim(0, max(1, max_count * 1.08))
                    ax.ticklabel_format(axis='y', style='plain')
                ax.grid(axis='y', alpha=.2)
                fig.tight_layout()
                label = f'{key[1]} — {metric}'
                out.append(f'<section><h3>{esc(label)}</h3><p class="muted">Valid: {number(entry["valid"])} / {number(denominator)}</p>{image(fig, label)}</section>')
            out.append('</div>')
    out.append('<details><summary>Input files and settings</summary><ul>')
    out.extend(f'<li>{esc(path)}</li>' for path in paths)
    out.append(f'</ul><p>Chunk size: {number(args.chunksize)}. Y scale: {"symmetric log (zero visible)" if args.log_y else "linear"}. Input files must not overlap if counts are to represent unique panel records.</p></details></main></body></html>')
    return '\n'.join(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('sites', nargs='+', type=Path, help='One or more TSV .sites or .sites.gz files')
    parser.add_argument('-o', '--output', type=Path, default=Path('panel_report.html'))
    parser.add_argument('--config', type=Path, help='Optional panel cloudgene.yaml with sample metadata')
    parser.add_argument('--samples', type=int, help='Explicit total panel sample count')
    parser.add_argument('--bins', type=int, default=50, help='Number of bins per histogram (default: 50)')
    parser.add_argument('--chunksize', type=int, default=200_000, help='Rows per chunk (default: 200000)')
    parser.add_argument('--log-y', action='store_true', help='Use a symmetric logarithmic count axis')
    parser.add_argument('--snps-only-af', action='store_true', help='Restrict AF distributions to biallelic SNPs')
    args = parser.parse_args()
    if args.bins < 1 or args.chunksize < 1 or (args.samples is not None and args.samples < 0):
        parser.error('bins/chunksize must be positive; samples must be nonnegative')
    resolved = [p.resolve() for p in args.sites]
    if len(set(resolved)) != len(resolved):
        parser.error('Duplicate input files')
    if args.output.resolve() in resolved or (args.config and args.output.resolve() == args.config.resolve()):
        parser.error('Output must not overwrite an input file')
    try:
        total, pops = sample_metadata(args.config, args.samples)
        variants, snps, frequencies = analyze(args.sites, args.bins, args.chunksize, args.snps_only_af)
        report = make_report(args.sites, variants, snps, frequencies, total, pops, args)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding='utf-8')
    except (OSError, ValueError, ImportError) as exc:
        parser.exit(1, f'Error: {exc}\n')
    print(f'Report written to {args.output}')


if __name__ == '__main__':
    main()
