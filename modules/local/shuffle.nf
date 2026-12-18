process SHUFFLE {
    
    publishDir params.output, mode: 'copy'
    
    input:
    tuple val(input_name), path(input, stageAs: 'source/*')

    output:
    tuple val("${input_name}_recom"), path("*_recom.${params.recom_format_out}"), emit: recom_ch
    
    script:
    def seed = ImputationPanelsUtil.getSeed()
     """
    rand-recom "$input" --seed $seed --uniform --target-length ${params.target_length} -O ${params.recom_format_out} -o "${input_name}_recom.${params.recom_format_out}"
    """

}
