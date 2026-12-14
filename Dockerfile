FROM condaforge/miniforge3:latest

WORKDIR /opt
COPY environment.yml .
RUN conda env create -f environment.yml && conda clean --all --yes
ENV PATH="/opt/conda/envs/nf-imputationserver/bin:${PATH}"

# rand-recom is unavailable on Bioconda.
COPY --chmod=755 files/bin/rand-recom /usr/local/bin/rand-recom
