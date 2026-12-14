process CREATE_EAGLE_BCF {
    publishDir params.output + '/bcfs', mode: 'copy'

    input:
    path input, stageAs: 'source/*'

    output:
    path '*.bcf'
    path '*.bcf.csi'

    script:
    def bcf = ImputationPanelsUtil.inputStem(input.fileName) + '.bcf'
    def prepare = input.name ==~ /.*\.bcf(\.gz)?/ ?
        "cp \"$input\" \"$bcf\"" :
        "bcftools view -Ob -o \"$bcf\" \"$input\""
    """
    $prepare
    bcftools index --csi "$bcf"
    """
}

process COPY_EAGLE_MAP {
    publishDir params.output + '/map', mode: 'copy'

    input:
    path geneticMap, stageAs: 'source/*'

    output:
    path '*', type: 'file'

    script:
    """
    cp "$geneticMap" .
    """
}
