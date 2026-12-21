FROM python@sha256:82bc3c539b8813ada9d68c63b40158fa002f7f33de9bf3312a3dfdc0620dff56
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv/drs
COPY . .
RUN python -m pip install --no-index --no-cache-dir --require-hashes --find-links=wheels -r requirements.txt && mkdir /state && chown 65532:65532 /state
USER 65532:65532
ENTRYPOINT ["python","-I","-B","/srv/drs/service.py"]
