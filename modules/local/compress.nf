process COMPRESS {
    
    publishDir params.output + '/msavs', mode: 'copy'
    
    input:
    path(input)

    output:
    path("*.msav")
    
    script:
    def input_name = ImputationPanelsUtil.inputStem(input)
     """
    minimac4 --compress-reference "${input}" -o "${input_name}.msav"
    rm ${input}
    """

}
