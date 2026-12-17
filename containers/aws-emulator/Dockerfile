ARG AMAZON_LINUX_IMAGE=public.ecr.aws/amazonlinux/amazonlinux:2023.12.20261209.0-minimal@sha256:9cddb4769c6ef84fc913e64b14bc1986b92e9bf2854d9bdcd18b6015b2cdf8fb

FROM ${AMAZON_LINUX_IMAGE} AS verification
ARG TARGETARCH
ARG AWS_EMULATOR_VERSION=1.0.1111
ARG AWS_EMULATOR_PACKAGE_ARCH=x86_64
ARG AWS_EMULATOR_PUBLIC_KEY_FINGERPRINT="98BCF336A3BE53B734E967C52E5BF49BD940F624"
ARG AWS_EMULATOR_PACKAGE_URL="https://downloads.aws.com/aws-emulator/packages/aws-emulator/LTS/aws-emulator-${AWS_EMULATOR_VERSION}-1-${AWS_EMULATOR_PACKAGE_ARCH}.rpm"
ARG AWS_EMULATOR_SIGNATURE_URL="https://downloads.aws.com/aws-emulator/packages/aws-emulator/LTS/aws-emulator-${AWS_EMULATOR_VERSION}-1-${AWS_EMULATOR_PACKAGE_ARCH}.rpm.sig"
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
RUN case "${TARGETARCH}:${AWS_EMULATOR_PACKAGE_ARCH}" in \
        amd64:x86_64|arm64:aarch64) ;; \
        *) echo "Arquitetura não suportada: ${TARGETARCH}:${AWS_EMULATOR_PACKAGE_ARCH}" >&2; exit 1 ;; \
    esac \
    && curl --fail --location --silent --show-error --output /tmp/aws-emulator.rpm "$AWS_EMULATOR_PACKAGE_URL" \
    && curl --fail --location --silent --show-error --output /tmp/aws-emulator.rpm.sig "$AWS_EMULATOR_SIGNATURE_URL" \
    && curl --fail --location --silent --show-error --output /tmp/aws-publishing.asc https://downloads.aws.com/keys/gpg/current.asc \
    && dnf swap -y gnupg2-minimal gnupg2 \
    && export GNUPGHOME=/tmp/gnupg \
    && mkdir -m 700 "$GNUPGHOME" \
    && gpg --batch --import /tmp/aws-publishing.asc \
    && actual_fingerprint=$(gpg --batch --with-colons --fingerprint ssm-publishing@amazon.com | awk -F: '$1 == "fpr" { print $10; exit }') \
    && expected_fingerprint=$(printf '%s' "$AWS_EMULATOR_PUBLIC_KEY_FINGERPRINT" | tr -d ' ') \
    && test "$actual_fingerprint" = "$expected_fingerprint" \
    && gpg --batch --verify /tmp/aws-emulator.rpm.sig /tmp/aws-emulator.rpm

FROM ${AMAZON_LINUX_IMAGE} AS runtime
ARG AWS_EMULATOR_VERSION=1.0.1111
ARG AWS_EMULATOR_COMMIT=7d0260587a02c6a9e6674cc59cf5a1d07cc170dc
COPY --from=verification /tmp/aws-emulator.rpm /tmp/aws-emulator.rpm
RUN rpm -i /tmp/aws-emulator.rpm \
    && version_output=$(aws-emulator -v) \
    && printf '%s\n' "$version_output" \
    && case "$version_output" in \
        *"${AWS_EMULATOR_VERSION}"*"${AWS_EMULATOR_COMMIT}"*) ;; \
        *) echo "Versão ou commit divergente" >&2; exit 1 ;; \
    esac \
    && mkdir -p /home/emulator/.aws/emulator /run/aws \
    && chown -R 10001:10001 /home/emulator /run/aws \
    && rm -f /tmp/aws-emulator.rpm
ENV HOME=/home/emulator \
    EMULATOR_BIND_ADDRESS=0.0.0.0 \
    EMULATOR_TELEMETRY=off
USER 10001:10001
EXPOSE 9297
ENTRYPOINT ["aws-emulator"]
CMD ["-p", "9297"]
