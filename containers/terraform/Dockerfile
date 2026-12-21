ARG TERRAFORM_IMAGE
FROM ${TERRAFORM_IMAGE}

ENV TF_CLI_CONFIG_FILE=/etc/terraform.rc

COPY containers/terraform/providers.tf /tmp/catalog-provider/providers.tf
COPY containers/terraform/.terraform.lock.hcl /tmp/catalog-provider/.terraform.lock.hcl
COPY containers/terraform/terraform.rc /etc/terraform.rc

RUN apk upgrade --no-cache \
    && terraform -chdir=/tmp/catalog-provider providers mirror /opt/terraform/providers \
    && rm -rf /tmp/catalog-provider

USER 10001:10001
