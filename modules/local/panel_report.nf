process PANEL_REPORT {
    publishDir params.output, mode: 'copy'

    input:
    path sites
    path config, name: 'cloudgene.yaml'
    val sampleCount

    output:
    path 'panel_report.html'

    script:
    def metadata = config ? '--config cloudgene.yaml' : ''
    def samples = sampleCount != '' ? "--samples ${sampleCount}" : ''
    """
    panel_report.py $metadata $samples -o panel_report.html -- *.sites*
    """
}
