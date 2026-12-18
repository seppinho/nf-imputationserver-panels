# nf-imputationserver-panels
This Nextflow pipeline creates Minimac4 reference panels or converts existing M3VCF files to MSAV.

- `--mode create` (default) accepts VCF and BCF, including `.vcf.gz` and `.bcf.gz`. It writes MSAV files, indexed sites with allele frequencies for the selected samples, a Cloudgene manifest and an HTML report by default. Use one chromosome per file. Input names can vary. The pipeline reads the chromosome from the records and names outputs `<project>.chr<chromosome>`, for example `study.chr1.bcf`, `study.chr1.sites.gz` and `study.chr1.msav` (or `study.chr1_recom.msav` with recombination).
- In create mode, use `--samples samples.txt` to select one sample ID per line, without a header. Omit the option or supply an empty or whitespace-only file to keep all samples. Each listed ID must exist in every input. Selection applies to Eagle BCFs, site frequencies (`AAF_ALL`), recombination and MSAV files. Convert mode ignores this option.
- Eagle uses the selected samples before recombination. VCF files are converted to BCF and existing BCF files are copied after any sample selection. Each file in `bcfs/` gets a new CSI index. Supply an Eagle genetic map with `--map` matching `--build hg19` (default) or `--build hg38`. The pipeline copies it to `map/` under its original name and sets `refEagle` and `mapEagle` in `cloudgene.yaml`.
- `--recom true` enables rand-recom before compression in create mode. The default is `false`. The default target length is 20,000,000 bp.
- `--mode convert` converts `.m3vcf.gz` inputs to MSAV only. It ignores recombination settings.

## Panel report

By default, both `create` and `report` write `output/<project>/panel_report.html`. Use `--skip_report` with `--mode create` to skip HTML generation. The flag has no effect on `--mode report`.

Create mode uses the sample count from the first processed chromosome after sample selection. All chromosomes should have the same samples.

To summarize an existing panel, pass non-overlapping `.sites` or `.sites.gz` files. No genetic map or genotype files are needed. Optionally supply `--report_config` to read population counts from a Cloudgene manifest. The report shows a total only when the manifest includes an ALL count.

```bash
nextflow run main.nf --mode report --project existing \
  --files 'existing/sites/*.sites.gz' --report_config existing/cloudgene.yaml
```

Update the local environment with `conda env update -f environment.yml` or rebuild the Docker image and use the development profile below. The published v0.1.2 image predates the report dependencies.

## Getting started
```
git clone https://github.com/seppinho/imputation-panels
docker build -t genepi/imputation-panels .
nextflow run main.nf -c tests/test_three_vcfs.config -profile development --map /path/to/hg19.txt.gz
```
## Profiles
We also provide profiles for `docker`, `singularity` and `slurm` in case you don't want to build the image locally. 
```
nextflow run main.nf -c tests/test_three_vcfs.config -profile docker --map /path/to/hg19.txt.gz
```

## Sample Config
```
params {
    mode = "create"
    map = "/path/to/hg19.txt.gz"
    recom = true
    project = "three_vcfs"
    files   = "tests/input/three/*.vcf.gz"
    target_length = 20000000
}
```
MSAV files are written to `output/${params.project}/msavs/`.
