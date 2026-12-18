process CREATE_SITES {
    input:
    tuple val(original), path(input, stageAs: 'source/*')

    output:
    tuple val(original), path('contig'), path('variants.sites.gz'), path('variants.sites.gz.tbi'), emit: variants
    path 'sample_count', emit: sample_count

    script:
    """
    bcftools query -l "$input" > sample_ids
    wc -l < sample_ids > sample_count
    echo -e "ID\tCHROM\tPOS\tREF\tALT\tAAF_ALL" > header
    bcftools +fill-tags "$input" -- -t AF | \\
        bcftools query -f '%CHROM:%POS:%REF:%FIRST_ALT\t%CHROM\t%POS\t%REF\t%FIRST_ALT\t%AF\n' \
        | cat header - \
        | bgzip > variants.sites.gz
    tabix  -f  -s 2 -b 3 -e 3 -S 1 variants.sites.gz
    tabix -l "variants.sites.gz" > "contig"
    """
}

process PUBLISH_SITES {
    publishDir params.output + '/sites', mode: 'copy'

    input:
    tuple val(stem), path(sites), path(idx)

    output:
    path "${stem}.sites.gz", emit: sites_ch
    path "${stem}.sites.gz.tbi"

    script:
    """
    cp "$sites" "${stem}.sites.gz"
    cp "$idx" "${stem}.sites.gz.tbi"
    """
}
