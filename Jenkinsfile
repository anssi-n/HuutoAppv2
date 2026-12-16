// https://github.com/anssi-n/jenkins-pipeline-library.git
@Library('shared-library') _

pipeline {
    agent {
        kubernetes {
            yaml '''
apiVersion: v1
kind: Pod
metadata:
  name: huutoapp
  namespace: jenkins-agents
spec:   
  serviceAccountName: jenkins-agent
  nodeSelector:
    jenkins-agent: true
  containers:
  - name: kaniko
    image: registry.gitlab.com/gitlab-ci-utils/container-images/kaniko:debug
    command: ["cat"]
    tty: true
    workingDir: /home/jenkins/agent
    env:
    - name: SSL_CERT_FILE
      value: /etc/ssl/trust/ca-certificates.crt
    resources:
      requests:
        cpu: "500m"
        memory: "1Gi"
    volumeMounts:
    - name: docker-config
      mountPath: /kaniko/.docker
    - name: trust-bundle
      mountPath: /etc/ssl/trust
      readOnly: true

  - name: trivy
    image: aquasec/trivy:latest
    command: ["cat"]
    tty: true
    workingDir: /home/jenkins/agent
    env:
    - name: SSL_CERT_FILE
      value: /etc/ssl/trust/ca-certificates.crt
    volumeMounts:
    - name: docker-config
      mountPath: /docker-config
    - name: trust-bundle
      mountPath: /etc/ssl/trust
      readOnly: true

  - name: cosign
    #image: cgr.dev/chainguard/cosign:latest-dev
    image: ghcr.io/sigstore/cosign/cosign:v3.1.3-dev
    command:
    - "cat"
    tty: true
    securityContext:
      runAsUser: 0
    env:
    - name: SSL_CERT_FILE
      value: /etc/ssl/trust/ca-certificates.crt
    - name: VAULT_ADDR
      value: https://vault.anyman.homelab:8200
    - name: VAULT_TOKEN
      valueFrom:
        secretKeyRef:
          name: vault-token-for-jenkins
          key: token
    volumeMounts:
    - name: docker-config
      mountPath: /docker-config
    - name: trust-bundle
      mountPath: /etc/ssl/trust
      readOnly: true
  volumes:
  - name: docker-config
    secret:      
      secretName: harbor-credentials   
      items:
      - key: .dockerconfigjson
        path: config.json
  - name: trust-bundle
    configMap:
      name: internal-ca-bundle
'''
        }
    }
    environment {
        REGISTRY = "harbor.anyman.homelab"
    }
    stages {
        stage('Determine target tag') {
            steps {
                container('jnlp') {
                    checkout scm
                    script {
                        def git_tag = sh(script: 'git describe --tags --exact-match 2>/dev/null || echo ""', returnStdout: true).trim()
                        if (git_tag && git_tag.startsWith("v")) {
                            env.IMAGE_TAG = git_tag.substring(1)
                            env.IS_RELEASE = "true"
                        } else {
                            env.IMAGE_TAG = "dev-${env.BUILD_NUMBER}"
                            env.IS_RELEASE = "false"
                        }
                    }
                }
            }
        }
        stage('Build and sign container images') {
            steps {
                script {
                    buildAndSignImage(
                        registry: env.REGISTRY,
                        imageName: "huutoapp/huutoapi",
                        dockerfile: "Dockerfile.huutoapi",
                        imageTag: env.IMAGE_TAG,
                        isRelease: env.IS_RELEASE
                    )

                    buildAndSignImage(
                        registry: env.REGISTRY,
                        imageName: "huutoapp/huutoworker",
                        dockerfile: "Dockerfile.huutoworker",
                        imageTag: env.IMAGE_TAG,
                        isRelease: env.IS_RELEASE
                    )

                    buildAndSignImage(
                        registry: env.REGISTRY,
                        imageName: "huutoapp/huutomcp",
                        dockerfile: "Dockerfile.huutomcp",
                        imageTag: env.IMAGE_TAG,
                        isRelease: env.IS_RELEASE
                    )
                }
            }
        }
    }
}
