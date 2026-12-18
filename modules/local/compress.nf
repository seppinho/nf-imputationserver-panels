process COMPRESS {
    
    publishDir params.output + '/msavs', mode: 'copy'
    
    input:
    tuple val(input_name), path(input, stageAs: 'source/*')

    output:
    path("*.msav")
    
    script:
     """
    minimac4 --compress-reference "${input}" -o "${input_name}.msav"
    """

}
