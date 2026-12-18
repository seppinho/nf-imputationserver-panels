requiredParams = [
    'project', 'files'
]

for (param in requiredParams) {
    if (params[param] == null) {
      exit 1, "Parameter ${param} is required."
    }

}
params.output = "output/${params.project}"
include { CREATE_EAGLE_BCF; COPY_EAGLE_MAP } from '../modules/local/create_eagle'
include { PANEL_REPORT } from '../modules/local/panel_report'
include { CREATE_SITES; PUBLISH_SITES } from '../modules/local/create_sites'
include { SHUFFLE  } from '../modules/local/shuffle'
include { COMPRESS } from '../modules/local/compress'
include { CONVERT } from '../modules/local/convert'
include { SELECT_SAMPLES } from '../modules/local/select_samples'

workflow NF_IMPUTATIONSERVER_PANELS {

    if (!(params.mode in ['create', 'convert', 'report'])) {
        error 'Use --mode create, convert or report'
    }
    if (!(params.recom instanceof Boolean)) {
        error 'Use --recom true or false'
    }

    def files = Channel.fromPath(params.files, checkIfExists: true)

    if (params.mode == 'convert') {
        CONVERT(files)
    } else if (params.mode == 'report') {
        def config = params.report_config ? file(params.report_config, checkIfExists: true, glob: false) : []
        def sites = files.filter { it.name.endsWith('.sites') || it.name.endsWith('.sites.gz') }
            .ifEmpty { error 'Provide .sites or .sites.gz files with --files' }
        PANEL_REPORT(sites.toSortedList(), config, '')
    } else {
        if (!(params.project.toString() ==~ /[A-Za-z0-9_][A-Za-z0-9_.-]*/)) {
            error 'Use a project name starting with a letter, digit or underscore and containing only letters, digits, underscores, dots or hyphens'
        }
        if (!(params.build in ['hg19', 'hg38'])) {
            error 'Use --build hg19 or hg38'
        }
        if (!params.map || params.map instanceof Boolean) {
            error 'Provide a genetic map file with --map for create mode'
        }
        def eagleMap = file(params.map, checkIfExists: true, glob: false)
        if (!eagleMap.isFile()) {
            error '--map must point to a single file'
        }
        if (params.samples instanceof Boolean) {
            error 'Provide a sample ID file with --samples'
        }
        if (params.samples) {
            def samples = file(params.samples, checkIfExists: true, glob: false)
            if (!samples.isFile()) {
                error '--samples must point to a single file'
            }
            if (samples.withReader { reader -> reader.iterator().any { it.trim() } }) {
                SELECT_SAMPLES(files, samples)
                files = SELECT_SAMPLES.out
            }
        }

        COPY_EAGLE_MAP(eagleMap)
        CREATE_SITES(files.map { input -> tuple(input, input) })
        def panels = CREATE_SITES.out.variants.toList().flatMap { entries ->
            def seen = [] as Set
            entries.collect { input, contig, sites, idx ->
                def chr = PanelManifest.chromosome(contig.text.trim(), params.build, input)
                if (!seen.add(chr)) {
                    error "Multiple input files for chromosome $chr"
                }
                tuple("${params.project}.chr${chr}", input, sites, idx)
            }
        }
        def references = panels.map { stem, input, sites, idx -> tuple(stem, input) }
        CREATE_EAGLE_BCF(references)
        PUBLISH_SITES(panels.map { stem, input, sites, idx -> tuple(stem, sites, idx) })
        if (!params.skip_report) {
            def sampleCount = CREATE_SITES.out.sample_count.first().map { it.text.trim().toInteger() }
            PANEL_REPORT(PUBLISH_SITES.out.sites_ch.toSortedList(), [], sampleCount)
        }

        if (params.recom) {
            SHUFFLE(references)
            references = SHUFFLE.out.recom_ch
        }
        COMPRESS(references)

        panels.count()
            .map { PanelManifest.render(params, eagleMap.name) }
            .collectFile(name: 'cloudgene.yaml', storeDir: params.output)
    }
}
