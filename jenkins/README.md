Absolutely. One correction to the earlier guide: for the **Jenkins Helm chart**, the admin credential should be retrieved from the Kubernetes Secret rather than assuming `initialAdminPassword` exists inside `/var/jenkins_home`.

Below is the **complete corrected Markdown file**, ready to copy.

````markdown
# Jenkins on Kubernetes — Complete Installation Guide

This guide installs Jenkins on Kubernetes using the official Jenkins Helm chart.

The setup is suitable for a local/lab Kubernetes cluster. It uses the `local-path` StorageClass when available.

> For production, use durable cloud/network-backed storage instead of node-local `local-path` storage.

---

# 1. Prerequisites

Verify that Kubernetes is accessible:

```bash
kubectl cluster-info
kubectl get nodes
````

Verify Helm:

```bash
helm version
```

Check available StorageClasses:

```bash
kubectl get storageclass
```

For this setup, we will use:

```text
local-path
```

---

# 2. Create Jenkins Namespace

Create the namespace:

```bash
kubectl create namespace jenkins
```

Verify:

```bash
kubectl get namespace jenkins
```

Expected:

```text
NAME      STATUS
jenkins   Active
```

---

# 3. Add the Official Jenkins Helm Repository

Add the Jenkins Helm repository:

```bash
helm repo add jenkins https://charts.jenkins.io
```

Update Helm repositories:

```bash
helm repo update
```

Verify the Jenkins chart:

```bash
helm search repo jenkins
```

You should see:

```text
NAME             CHART VERSION   APP VERSION
jenkins/jenkins  ...
```

---

# 4. Inspect the Jenkins Helm Chart

Before installing Jenkins, inspect the available chart values:

```bash
helm show values jenkins/jenkins > jenkins-default-values.yaml
```

You can search the values file:

```bash
grep -n "admin" jenkins-default-values.yaml
```

You can also inspect the chart version:

```bash
helm show chart jenkins/jenkins
```

---

# 5. Check the StorageClass

Verify that `local-path` exists:

```bash
kubectl get storageclass
```

Expected example:

```text
NAME                   PROVISIONER
local-path (default)   rancher.io/local-path
```

If your StorageClass has a different name, use that name in `jenkins-values.yaml`.

For example:

```yaml
storageClass: local-path
```

---

# 6. Create Jenkins Values File

Create:

```text
jenkins-values.yaml
```

Example:

```yaml
controller:
  serviceType: ClusterIP
  servicePort: 8080

  resources:
    requests:
      cpu: 500m
      memory: 1Gi
    limits:
      cpu: 1
      memory: 2Gi

  installPlugins:
    - kubernetes
    - workflow-aggregator
    - git
    - configuration-as-code

  persistence:
    enabled: true
    storageClass: local-path
    size: 8Gi
```

---

# 7. Understand the Values File

## Service

```yaml
controller:
  serviceType: ClusterIP
  servicePort: 8080
```

This creates an internal Kubernetes Service:

```text
Jenkins Service
      |
      | :8080
      v
Jenkins Controller Pod
```

Because it is a `ClusterIP`, it isn't directly exposed outside the cluster.

We will use port-forwarding for local access.

---

## Resource Requests and Limits

```yaml
resources:
  requests:
    cpu: 500m
    memory: 1Gi

  limits:
    cpu: 1
    memory: 2Gi
```

This means:

```text
CPU request    = 500m
CPU limit      = 1 CPU

Memory request = 1Gi
Memory limit   = 2Gi
```

The Kubernetes scheduler uses the requests when deciding where to place the Jenkins Pod.

---

## Plugins

```yaml
installPlugins:
  - kubernetes
  - workflow-aggregator
  - git
  - configuration-as-code
```

Important plugins:

### kubernetes

Allows Jenkins to dynamically create Kubernetes agent Pods.

### workflow-aggregator

Provides Jenkins Pipeline functionality.

### git

Provides Git integration.

### configuration-as-code

Allows Jenkins configuration to be managed as code.

---

# 8. Persistent Storage

Jenkins stores its important data under:

```text
/var/jenkins_home
```

Examples include:

```text
Jenkins configuration
Jobs
Pipelines
Plugins
Credentials metadata
Users
Build history
```

The values file enables persistent storage:

```yaml
persistence:
  enabled: true
  storageClass: local-path
  size: 8Gi
```

The architecture becomes:

```text
Jenkins Pod
    |
    v
/var/jenkins_home
    |
    v
PVC
    |
    v
StorageClass
    |
    v
Persistent Volume
```

---

# 9. Install Jenkins

Run:

```bash
helm install jenkins jenkins/jenkins \
  --namespace jenkins \
  --values jenkins-values.yaml
```

Verify the Helm release:

```bash
helm list -n jenkins
```

Expected:

```text
NAME      NAMESPACE   STATUS
jenkins   jenkins     deployed
```

---

# 10. Check Jenkins Pod

Run:

```bash
kubectl get pods -n jenkins
```

Initially you might see:

```text
jenkins-0   0/1   ContainerCreating
```

Wait until:

```text
jenkins-0   1/1   Running
```

Watch the Pod:

```bash
kubectl get pods -n jenkins -w
```

---

# 11. Check All Jenkins Resources

Run:

```bash
kubectl get all -n jenkins
```

You should see resources similar to:

```text
pod/jenkins-0

service/jenkins

statefulset.apps/jenkins
```

Depending on the Jenkins chart version, the controller may be deployed as a StatefulSet.

---

# 12. Check Persistent Volume Claim

Run:

```bash
kubectl get pvc -n jenkins
```

Expected:

```text
NAME      STATUS   VOLUME
jenkins   Bound    pvc-xxxxxxxx
```

The exact PVC name can vary depending on the chart version.

If the PVC is stuck in:

```text
Pending
```

check:

```bash
kubectl describe pvc -n jenkins <pvc-name>
```

Also check:

```bash
kubectl get storageclass
```

---

# 13. Check Jenkins Service

Run:

```bash
kubectl get svc -n jenkins
```

You should see something similar to:

```text
NAME      TYPE        CLUSTER-IP      PORT(S)
jenkins   ClusterIP   10.x.x.x        8080/TCP
```

The traffic flow is:

```text
Client
   |
   | :8080
   v
Jenkins Service
   |
   v
Jenkins Controller Pod
   |
   v
Container :8080
```
Yes. Add the Ingress as the **external access method** instead of relying only on `kubectl port-forward`.

Place this section after **"Check Jenkins Service"** and before **"Access Jenkins"**:

````markdown

---

# 14. Expose Jenkins Using NGINX Ingress

If an NGINX Ingress Controller is already installed in the cluster, create an Ingress for Jenkins.

Create:

```text
jenkins-ingress.yaml
````

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: jenkins-ingress
  namespace: jenkins
spec:
  ingressClassName: nginx

  rules:
    - host: jenkins.localtest.me
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: jenkins
                port:
                  number: 8080
```

Apply it:

```bash
kubectl apply -f jenkins-ingress.yaml
```

Verify:

```bash
kubectl get ingress -n jenkins
```

You should see:

```text
NAME              CLASS   HOSTS                  ADDRESS
jenkins-ingress   nginx   jenkins.localtest.me   ...
```

The traffic flow is:

```text
Browser
   |
   | http://jenkins.localtest.me
   v
NGINX Ingress Controller
   |
   | HTTP :8080
   v
Jenkins Service
   |
   | targetPort
   v
Jenkins Controller Pod
```

Because `jenkins.localtest.me` resolves to localhost, it is convenient for local testing when your NGINX Ingress Controller is accessible through localhost.

Test:

```text
http://jenkins.localtest.me
```

---

## Verify the Ingress Backend

Check the Service:

```bash
kubectl get svc jenkins -n jenkins
```

Check the endpoints:

```bash
kubectl get endpoints jenkins -n jenkins
```

You should see the Jenkins Pod IP and port.

For example:

```text
NAME      ENDPOINTS
jenkins   10.42.0.10:8080
```

This confirms:

```text
Ingress
   |
   v
Service :8080
   |
   v
Jenkins Pod :8080
```

---

## Port Forward vs Ingress

You now have two ways to access Jenkins.

### Port Forward

```bash
kubectl port-forward svc/jenkins 8080:8080 -n jenkins
```

Then:

```text
http://localhost:8080
```

Traffic:

```text
Your Machine
     |
     v
kubectl port-forward
     |
     v
Jenkins Service
     |
     v
Jenkins Pod
```

### NGINX Ingress

```text
Your Browser
     |
     | http://jenkins.localtest.me
     v
NGINX Ingress Controller
     |
     v
Jenkins Service
     |
     v
Jenkins Pod
```

For learning Kubernetes networking, the **Ingress approach is preferable** because it demonstrates the normal:

```text
Client
  ↓
Ingress
  ↓
Service
  ↓
Pod
```

architecture.

---

## If You Get "Too Many Redirects"

If Jenkins is configured to expect HTTPS while NGINX is forwarding HTTP, you can encounter redirect loops.

For a basic local HTTP setup, make sure Jenkins is configured consistently with:

```text
Browser → HTTP → NGINX → HTTP → Jenkins
```

For production, use HTTPS/TLS at the Ingress and configure Jenkins' external URL appropriately.

Check the Jenkins URL under:

```text
Manage Jenkins
    ↓
System
    ↓
Jenkins URL
```

For this local setup it should be:

```text
http://jenkins.localtest.me/
```

````

### Your final installation flow becomes

```text
1. Kubernetes prerequisites
        ↓
2. Jenkins namespace
        ↓
3. Jenkins Helm repository
        ↓
4. StorageClass
        ↓
5. jenkins-values.yaml
        ↓
6. Helm install
        ↓
7. Jenkins Pod + PVC + Service
        ↓
8. NGINX Ingress
        ↓
9. http://jenkins.localtest.me
        ↓
10. Jenkins login
        ↓
11. Kubernetes dynamic agents
````

One important point: **your Ingress is correct because your Jenkins Service exposes port `8080`**. The Ingress sends traffic to `jenkins:8080`; it does not need to know the Pod's actual IP.

---

# 14. Access Jenkins Using Port Forward

Because Jenkins is configured as:

```yaml
serviceType: ClusterIP
```

it isn't exposed externally.

For local access:

```bash
kubectl port-forward svc/jenkins 8080:8080 -n jenkins
```

You should see:

```text
Forwarding from 127.0.0.1:8080 -> 8080
```

Open:

```text
http://localhost:8080
```

Keep the port-forward command running.

---

# 15. Get Jenkins Admin Username

The official Jenkins Helm chart creates a Kubernetes Secret containing the administrator credentials.

First list the Secrets:

```bash
kubectl get secrets -n jenkins
```

Look for the Jenkins credentials Secret.

With the standard chart configuration, it is commonly named:

```text
jenkins
```

Get the username:

```bash
kubectl get secret jenkins -n jenkins \
  -o jsonpath='{.data.jenkins-admin-user}' | base64 -d
```

Expected:

```text
admin
```

---

# 16. Get Jenkins Admin Password

Get the password:

```bash
kubectl get secret jenkins -n jenkins \
  -o jsonpath='{.data.jenkins-admin-password}' | base64 -d
```

Example:

```text
ETCpd7VAF4XWxCyqRvshh1%
```

The exact password will be different for your installation.

Login with:

```text
Username:
admin

Password:
<password returned by the command>
```

---

# 17. Important: InitialAdminPassword File May Not Exist

Do NOT assume this file exists:

```bash
/var/jenkins_home/secrets/initialAdminPassword
```

For a standard Jenkins Docker installation, you may encounter:

```text
/var/jenkins_home/secrets/initialAdminPassword
```

However, when Jenkins is installed using the official Helm chart, the chart can manage the administrator credentials through a Kubernetes Secret.

Therefore, prefer:

```bash
kubectl get secrets -n jenkins
```

and then:

```bash
kubectl get secret jenkins -n jenkins \
  -o jsonpath='{.data.jenkins-admin-password}' | base64 -d
```

---

# 18. If the Secret Isn't Named `jenkins`

Do not assume the Secret name.

List all Secrets:

```bash
kubectl get secrets -n jenkins
```

Then inspect a candidate Secret:

```bash
kubectl describe secret <secret-name> -n jenkins
```

You can also inspect Helm values:

```bash
helm get values jenkins -n jenkins -a
```

Search for administrator configuration:

```bash
helm get values jenkins -n jenkins -a | grep -A10 -B5 admin
```

---

# 19. Unlock Jenkins

Open:

```text
http://localhost:8080
```

If Jenkins shows:

```text
Unlock Jenkins
```

use the administrator password retrieved from the Kubernetes Secret.

After unlocking Jenkins, you will be presented with the setup wizard.

---

# 20. Create the Jenkins Administrator

After the initial unlock step, Jenkins can ask you to create the first administrator account.

Example:

```text
Username: admin
Password: <your chosen password>
```

or choose another username.

Important:

The Kubernetes Secret password is the bootstrap/admin credential generated by the Helm installation.

After completing the Jenkins setup, use the credentials configured in Jenkins for normal login.

---

# 21. Verify Jenkins

Check the controller:

```bash
kubectl get pods -n jenkins
```

Check the StatefulSet:

```bash
kubectl get statefulset -n jenkins
```

Check the Service:

```bash
kubectl get svc -n jenkins
```

Check the PVC:

```bash
kubectl get pvc -n jenkins
```

Check logs:

```bash
kubectl logs -n jenkins jenkins-0
```

Or:

```bash
kubectl logs -n jenkins statefulset/jenkins
```

---

# 22. Check Jenkins Events

If Jenkins doesn't start:

```bash
kubectl get events -n jenkins --sort-by='.lastTimestamp'
```

Describe the Pod:

```bash
kubectl describe pod -n jenkins jenkins-0
```

Look at:

```text
Events:
```

---

# 23. Jenkins Architecture on Kubernetes

After installation:

```text
                    Kubernetes Cluster

                       jenkins namespace
                              |
                              v
                      Jenkins Service
                        ClusterIP:8080
                              |
                              v
                    Jenkins Controller
                              |
                              v
                       /var/jenkins_home
                              |
                              v
                             PVC
                              |
                              v
                        Persistent Volume
```

---

# 24. Jenkins Controller vs Jenkins Agent

This is one of the most important concepts when running Jenkins on Kubernetes.

The Jenkins Controller manages:

```text
Jenkins UI
Jenkins API
Pipeline orchestration
Job configuration
Credentials
Scheduling builds
Managing agents
```

The actual build work should generally run on Jenkins Agents.

The architecture becomes:

```text
                  Jenkins Controller
                         |
                         |
                  Kubernetes Plugin
                         |
             +-----------+-----------+
             |           |           |
             v           v           v
          Agent Pod   Agent Pod   Agent Pod
           Build #1    Build #2    Build #3
```

---

# 25. Dynamic Kubernetes Agents

When a pipeline starts:

```text
Pipeline starts
      |
      v
Jenkins Controller
      |
      v
Kubernetes Plugin
      |
      v
Create Agent Pod
      |
      v
Agent executes pipeline
      |
      v
Pipeline finishes
      |
      v
Agent Pod removed
```

This is one of the main benefits of Jenkins running with Kubernetes.

---

# 26. Kubernetes Plugin

Verify that the Kubernetes plugin is installed.

In Jenkins:

```text
Manage Jenkins
    |
    v
Plugins
    |
    v
Installed plugins
```

Look for:

```text
Kubernetes
```

The Helm values file also installs it:

```yaml
controller:
  installPlugins:
    - kubernetes
```

---

# 27. Example Jenkins Pipeline Using Kubernetes Agent

Example Jenkinsfile:

```groovy
pipeline {
    agent {
        kubernetes {
            yaml '''
apiVersion: v1
kind: Pod
spec:
  containers:
    - name: kubectl
      image: bitnami/kubectl:latest
      command:
        - sleep
      args:
        - 99d
'''
        }
    }

    stages {

        stage('Test') {
            steps {

                container('kubectl') {
                    sh 'kubectl version --client'
                }

            }
        }
    }
}
```

The flow is:

```text
Jenkins Controller
        |
        | Kubernetes API
        v
Temporary Agent Pod
        |
        v
Execute Pipeline
        |
        v
Pipeline Complete
        |
        v
Agent Pod Removed
```

---

# 28. Useful Troubleshooting Commands

## Jenkins Pod

```bash
kubectl get pods -n jenkins
```

---

## Detailed Pod information

```bash
kubectl describe pod -n jenkins jenkins-0
```

---

## Jenkins logs

```bash
kubectl logs -n jenkins jenkins-0
```

---

## Jenkins Service

```bash
kubectl get svc -n jenkins
```

---

## Service endpoints

```bash
kubectl get endpoints -n jenkins
```

Or:

```bash
kubectl get endpointslice -n jenkins
```

---

## PVC

```bash
kubectl get pvc -n jenkins
```

Detailed information:

```bash
kubectl describe pvc -n jenkins <pvc-name>
```

---

## StorageClass

```bash
kubectl get storageclass
```

---

## Jenkins Events

```bash
kubectl get events -n jenkins --sort-by='.lastTimestamp'
```

---

# 29. Upgrade Jenkins

First check the Helm release:

```bash
helm list -n jenkins
```

Update the Helm repository:

```bash
helm repo update
```

Upgrade:

```bash
helm upgrade jenkins jenkins/jenkins \
  --namespace jenkins \
  --values jenkins-values.yaml
```

Check:

```bash
kubectl get pods -n jenkins
```

Before production upgrades, review Jenkins and chart compatibility and test the upgrade.

---

# 30. Uninstall Jenkins

For a lab installation:

```bash
helm uninstall jenkins -n jenkins
```

Check:

```bash
kubectl get all -n jenkins
```

Check the PVC:

```bash
kubectl get pvc -n jenkins
```

The PVC may remain after Helm uninstall depending on the chart/storage configuration.

If you intentionally want to delete Jenkins data:

```bash
kubectl delete pvc -n jenkins <pvc-name>
```

WARNING:

Deleting the PVC can permanently delete Jenkins data depending on the underlying PersistentVolume and its reclaim policy.

---

# 31. Production Considerations

The configuration in this guide is primarily for a local/lab Kubernetes cluster.

For production, review the following.

## Persistent Storage

Avoid relying on node-local storage such as:

```text
local-path
hostPath
```

for important Jenkins controller data.

Use durable storage appropriate for your environment.

Examples:

```text
AWS EBS
AWS EFS
GCP Persistent Disk
Azure Disk
NFS
Enterprise storage
```

---

## Security

Avoid giving Jenkins unrestricted:

```text
cluster-admin
```

permissions unless there is a specific requirement.

Use:

```text
ServiceAccount
RBAC
least privilege
```

---

## Credentials

Do not hardcode:

```text
Passwords
API tokens
AWS credentials
SSH private keys
Secrets
```

Use Jenkins Credentials or an approved external secret-management solution.

---

## Jenkins Agents

Prefer ephemeral Kubernetes agents for build workloads.

Do not run untrusted builds directly on the Jenkins controller.

---

## Controller Availability

Increasing:

```yaml
replicas: 3
```

does not automatically make Jenkins Controller highly available.

Jenkins controller state is persistent and requires appropriate storage and architecture.

---

# 32. Complete Installation Commands

For quick reference:

```bash
# Create namespace
kubectl create namespace jenkins

# Add Jenkins Helm repository
helm repo add jenkins https://charts.jenkins.io

# Update repositories
helm repo update

# Check StorageClasses
kubectl get storageclass

# Create values file
vi jenkins-values.yaml

# Install Jenkins
helm install jenkins jenkins/jenkins \
  -n jenkins \
  -f jenkins-values.yaml

# Check Helm release
helm list -n jenkins

# Check Pods
kubectl get pods -n jenkins

# Check all resources
kubectl get all -n jenkins

# Check PVC
kubectl get pvc -n jenkins

# Check Service
kubectl get svc -n jenkins

# Port-forward Jenkins
kubectl port-forward svc/jenkins 8080:8080 -n jenkins

# Get admin username
kubectl get secret jenkins -n jenkins \
  -o jsonpath='{.data.jenkins-admin-user}' | base64 -d

# Get admin password
kubectl get secret jenkins -n jenkins \
  -o jsonpath='{.data.jenkins-admin-password}' | base64 -d

# Open Jenkins
# http://localhost:8080
```

---

# 33. Final Architecture

The complete Jenkins-on-Kubernetes architecture:

```text
                         Kubernetes Cluster
                                |
                                |
                         jenkins namespace
                                |
                                v
                       Jenkins Controller
                                |
                 +--------------+--------------+
                 |                             |
                 v                             v
          Jenkins Service                 Jenkins PVC
             :8080                              |
                 |                              v
                 |                       Persistent Storage
                 |
                 |
                 v
        Kubernetes Plugin
                 |
        +--------+--------+--------+
        |                 |        |
        v                 v        v
   Agent Pod #1      Agent Pod #2  Agent Pod #3
        |                 |        |
        v                 v        v
     Build #1          Build #2  Build #3
```

## Key concepts

```text
Jenkins Controller
        |
        +---- UI
        +---- API
        +---- Pipeline orchestration
        +---- Job configuration
        +---- Credentials
        +---- Agent management

Jenkins Agent
        |
        +---- Executes build
        +---- Runs tests
        +---- Builds artifacts
        +---- Builds container images
        +---- Runs deployment commands
```

The most important concept to remember is:

> **The Jenkins Controller orchestrates the work, while Kubernetes Agent Pods execute the work.**

```

### Official references

- Jenkins Kubernetes installation: https://www.jenkins.io/doc/book/installing/kubernetes/
- Jenkins Helm charts: https://github.com/jenkinsci/helm-charts
- Jenkins Kubernetes plugin: https://plugins.jenkins.io/kubernetes/
```
