# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0

FROM public.ecr.aws/lambda/python:3.13

# Install git using dnf with version specification
RUN dnf update -y && \
    dnf install -y git-2.45.2 && \
    dnf clean all && \
    rm -rf /var/cache/dnf

RUN pip install awscli==1.34.34 --force-reinstall

RUN pip install git-remote-codecommit==1.17

COPY . ./

RUN python3.13 -m pip install -r requirements.txt -t . \
    --no-cache-dir \
    --index-url https://pypi.org/simple

# Verify installations
RUN git --version
RUN aws --version
RUN python3.13 --version

# Create non-root user with specific UID/GID for Lambda compatibility
RUN groupadd -g 1001 appuser && \
    useradd -u 1001 -g appuser -m -s /bin/bash appuser

# Set proper permissions for Lambda execution
RUN chown -R appuser:appuser ${LAMBDA_TASK_ROOT} && \
    chmod -R 755 ${LAMBDA_TASK_ROOT}

# Switch to non-root user
USER appuser

# Command can be overwritten by providing a different command in the template directly.
CMD ["app.lambda_handler"]
