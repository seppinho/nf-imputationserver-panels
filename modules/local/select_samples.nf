process SELECT_SAMPLES {
    input:
    path input
    path samples, stageAs: 'ids.txt'

    output:
    path 'selected/*'

    script:
    def output = "selected/${input.name}"
    def format = input.name.endsWith('.bcf') || input.name.endsWith('.bcf.gz') ? 'b' :
        input.name.endsWith('.gz') ? 'z' : 'v'
    """
    mkdir selected
    awk 'NR > 1 && NF {print \$1}' ids.txt > ids
    bcftools view -S ids -O$format -o "$output" "$input"
    """
}
