import groovy.json.JsonOutput

class PanelManifest {
    static String render(List metadata, Map options, String mapName) {
        def id = options.project.toString()
        def build = options.build
        def stems = metadata.collect { file ->
            def contig = file.text.trim()
            def chr = contig.replaceFirst(/^chr/, '')
            if (!(chr ==~ /[1-9]|1[0-9]|2[0-2]|X|MT/) ||
                contig != (build == 'hg38' ? "chr$chr" : chr)) {
                throw new IllegalArgumentException("Expected one $build chromosome per file, found '$contig' in $file")
            }
            def stem = file.name - ~/\.chrom$/
            def candidates = []
            def matcher = stem =~ /(?<![0-9])$chr(?![0-9])/
            while (matcher.find()) {
                candidates << stem.substring(0, matcher.start()) + '$chr' + stem.substring(matcher.end())
            }
            candidates
        }
        def patterns = stems.inject { a, b -> a.intersect(b) }
        if (patterns.size() != 1) {
            throw new IllegalArgumentException('Use a consistent filename pattern with one chromosome number, e.g. panel.chr1.vcf.gz')
        }
        def stem = patterns.first()
        def suffix = options.recom ? '_recom' : ''
        def root = '${CLOUDGENE_APP_LOCATION}'
        def quote = { JsonOutput.toJson(it.toString()) }
        return """id: ${quote(id)}
name: ${quote(id)}
description: Reference panel for Michigan Imputation Server
version: ${quote(options.panel_version)}
category: RefPanel
properties:
  id: ${quote(id)}
  build: $build
  genotypes: ${quote(root + '/msavs/' + stem + suffix + '.msav')}
  sites: ${quote(root + '/sites/' + stem + '.sites.gz')}
  mapEagle: ${quote(root + '/map/' + mapName)}
  refEagle: ${quote(root + '/bcfs/' + stem + '.bcf')}
  populations:
    - id: "off"
      name: "Off"
      samples: -1
"""
    }
}
