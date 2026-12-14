# nf-imputationserver-panels
This Nextflow pipeline creates Minimac4 reference panels or converts existing M3VCF files to MSAV.

- `--mode create` (default) accepts VCF and BCF, including `.vcf.gz` and `.bcf.gz`. It writes MSAV files, indexed sites with allele frequencies for the selected samples and a Cloudgene manifest. Use one chromosome per file with consistent names such as `panel.chr1.bcf.gz` and `panel.chr2.bcf.gz`.
- In create mode, use `--samples samples.txt` to select one sample ID per line, without a header. Omit the option or supply an empty or whitespace-only file to keep all samples. Each listed ID must exist in every input. Selection applies to Eagle BCFs, site frequencies (`AAF_ALL`), recombination and MSAV files. Convert mode ignores this option.
- Eagle uses the selected samples before recombination. VCF files are converted to BCF and existing BCF files are copied after any sample selection. Each file in `bcfs/` gets a new CSI index. Supply an Eagle genetic map with `--map` matching `--build hg19` (default) or `--build hg38`. The pipeline copies it to `map/` under its original name and sets `refEagle` and `mapEagle` in `cloudgene.yaml`.
- `--recom true` enables rand-recom before compression in create mode. The default is `false`. The default target length is 20,000,000 bp.
- `--mode convert` converts `.m3vcf.gz` inputs to MSAV only. It ignores recombination settings.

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
