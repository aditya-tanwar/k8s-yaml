Yes. I’d structure it as a **clean end-to-end guide**, including the issue you just encountered: **the agent Pod being `Running` while Jenkins still shows it as `offline`**.

Below is the complete Markdown you can copy into `jenkins-kubernetes-agents.md`.

````markdown
# Jenkins Kubernetes Agents — Complete Setup Guide

This guide explains how to configure Jenkins to dynamically create Kubernetes Pods as build agents.

The architecture is:

```text
                         Kubernetes Cluster
                                |
                                |
                  +-------------+-------------+
                  |                           |
                  v                           v
          Jenkins Controller             Agent Namespace
          namespace: jenkins                    |
                  |                             |
                  | Kubernetes API              |
                  |                             |
                  +---------------------------->|
                                                |
                                      +---------+---------+
                                      |         |         |
                                      v         v         v
                                  Agent Pod Agent Pod Agent Pod
````

The Jenkins Controller manages the pipelines, while Kubernetes dynamically creates temporary Pods to execute the actual builds.

---

# 1. Prerequisites

You should already have:

* Kubernetes cluster
* Jenkins deployed on Kubernetes
* Jenkins Kubernetes plugin
* Jenkins Controller running
* Jenkins Service
* Jenkins Ingress or another way to access Jenkins

Check Kubernetes:

```bash
kubectl get nodes
```

Check Jenkins:

```bash
kubectl get pods -n jenkins
```

Expected:

```text
NAME       READY   STATUS
jenkins-0  2/2     Running
```

---

# 2. Install the Jenkins Kubernetes Plugin

The Jenkins Kubernetes plugin allows Jenkins to dynamically create Kubernetes Pods as agents.

If Jenkins was installed using the Jenkins Helm chart, add the plugin to:

```yaml
controller:
  installPlugins:
    - kubernetes
```

For example:

```yaml
controller:
  installPlugins:
    - kubernetes
    - workflow-aggregator
    - git
    - configuration-as-code
```

If Jenkins is already installed, verify the plugin from:

```text
Manage Jenkins
    ↓
Plugins
    ↓
Installed plugins
```

Search for:

```text
Kubernetes
```

You can also check from Kubernetes:

```bash
kubectl exec -n jenkins jenkins-0 -- \
  ls /var/jenkins_home/plugins | grep -i kubernetes
```

You should see something similar to:

```text
kubernetes.jpi
kubernetes-client-api.jpi
```

---

# 3. Understand the Architecture

Without Kubernetes agents:

```text
Jenkins Controller
       |
       +---- Build #1
       +---- Build #2
       +---- Build #3
```

With Kubernetes agents:

```text
                  Jenkins Controller
                         |
                         |
                  Kubernetes Plugin
                         |
                         v
                  Kubernetes API
                         |
          +--------------+--------------+
          |              |              |
          v              v              v
      Agent Pod      Agent Pod      Agent Pod
       Build #1       Build #2       Build #3
```

The lifecycle is:

```text
Pipeline starts
      |
      v
Jenkins needs an executor
      |
      v
Kubernetes Plugin
      |
      v
Create Agent Pod
      |
      v
Agent Pod starts
      |
      v
Jenkins Agent connects
      |
      v
Agent becomes ONLINE
      |
      v
Pipeline executes
      |
      v
Pipeline completes
      |
      v
Agent Pod is deleted
```

---

# 4. Jenkins Controller ServiceAccount

The Jenkins Controller needs permission to create and manage agent Pods.

Check which ServiceAccount the Jenkins Controller uses:

```bash
kubectl get pod jenkins-0 -n jenkins \
  -o jsonpath='{.spec.serviceAccountName}'
```

Expected:

```text
jenkins
```

If the ServiceAccount does not exist:

```bash
kubectl get sa jenkins -n jenkins
```

Create it:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: jenkins
  namespace: jenkins
```

---

# 5. RBAC for Jenkins Controller

The Jenkins Controller needs permissions to manage agent Pods.

For a simple lab setup, create:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: jenkins-agent
  namespace: jenkins

rules:
  - apiGroups:
      - ""
    resources:
      - pods
      - pods/exec
      - pods/log
      - secrets
      - configmaps
    verbs:
      - get
      - list
      - watch
      - create
      - delete
      - update
      - patch

---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: jenkins-agent
  namespace: jenkins

subjects:
  - kind: ServiceAccount
    name: jenkins
    namespace: jenkins

roleRef:
  kind: Role
  name: jenkins-agent
  apiGroup: rbac.authorization.k8s.io
```

Save as:

```text
jenkins-agent-rbac.yaml
```

Apply:

```bash
kubectl apply -f jenkins-agent-rbac.yaml
```

---

# 6. Verify Jenkins RBAC

Check whether Jenkins can create Pods:

```bash
kubectl auth can-i create pods \
  --as=system:serviceaccount:jenkins:jenkins \
  -n jenkins
```

Expected:

```text
yes
```

Check:

```bash
kubectl auth can-i get pods \
  --as=system:serviceaccount:jenkins:jenkins \
  -n jenkins
```

```bash
kubectl auth can-i delete pods \
  --as=system:serviceaccount:jenkins:jenkins \
  -n jenkins
```

```bash
kubectl auth can-i create pods/exec \
  --as=system:serviceaccount:jenkins:jenkins \
  -n jenkins
```

These should return:

```text
yes
```

---

# 7. Configure the Jenkins Kubernetes Cloud

Go to:

```text
Manage Jenkins
    ↓
Clouds
    ↓
Kubernetes
```

Create/configure a Kubernetes Cloud.

Example:

```text
Name:
kubernetes
```

Kubernetes API URL:

```text
https://kubernetes.default.svc
```

Namespace:

```text
jenkins
```

The Kubernetes API is accessible internally through:

```text
https://kubernetes.default.svc
```

Because the Jenkins Controller is running inside Kubernetes:

```text
Jenkins Controller
        |
        v
https://kubernetes.default.svc
        |
        v
Kubernetes API Server
```

Use the Cloud's connection test if available.

The connection should be successful before testing agents.

---

# 8. Create a Pod Template

Go to:

```text
Manage Jenkins
    ↓
Clouds
    ↓
Kubernetes
    ↓
Pod Templates
    ↓
Add Pod Template
```

Configure:

```text
Name:
linux-k8s

Namespace:
jenkins

Labels:
linux-k8s
```

The label is extremely important.

Your Jenkinsfile will use:

```groovy
agent {
    label 'linux-k8s'
}
```

Therefore:

```text
Pod Template label = linux-k8s
Pipeline label      = linux-k8s
```

They must match.

---

# 9. Pod Template Usage

Set:

```text
Usage:
Only build jobs with label expressions matching this node
```

This means the Pod Template will be used when a Jenkins job requests:

```text
linux-k8s
```

---

# 10. Configure the Jenkins Agent Container

Under:

```text
Containers
```

add a container.

Use:

```text
Name:
jnlp
```

Docker image:

```text
jenkins/inbound-agent:latest
```

The `jnlp` container is responsible for running the Jenkins agent process and communicating with the Jenkins Controller.

---

# 11. Enable "Inject Jenkins agent in agent container"

Enable:

```text
Inject Jenkins agent in agent container
```

This is important for the standard Kubernetes plugin setup.

Use:

```text
Inject Jenkins agent in agent container:
YES
```

The resulting configuration should be:

```text
Container:

Name:
jnlp

Docker image:
jenkins/inbound-agent:latest

Inject Jenkins agent:
YES
```

---

# 12. Do NOT Override the Agent Command

For the `jnlp` container:

```text
Command to run:
<empty>

Arguments to pass to the command:
<empty>
```

Do not configure:

```text
sleep
```

or:

```text
/bin/sh
```

for the Jenkins agent container.

The Kubernetes plugin needs to start the Jenkins agent process.

If you replace the agent command with:

```text
sleep
```

you can end up with:

```text
Pod = Running

but

Jenkins Agent = Offline
```

because the container is alive but the Jenkins agent process is not connected.

---

# 13. Workspace Volume

For a simple ephemeral agent, use:

```text
Workspace Volume:
Empty Dir Workspace Volume
```

This means the workspace is temporary.

Architecture:

```text
Agent Pod
    |
    v
emptyDir
    |
    v
Jenkins Workspace
```

When the Agent Pod is deleted, the workspace disappears.

This is normally desirable for ephemeral build agents.

---

# 14. Agent ServiceAccount

For the first test, you can use:

```text
Service Account:
jenkins
```

if the agent Pod itself needs to access Kubernetes using that ServiceAccount.

However, it is better to distinguish:

```text
Jenkins Controller ServiceAccount
```

from:

```text
Jenkins Agent ServiceAccount
```

The Controller ServiceAccount needs permissions to manage agent Pods.

The Agent ServiceAccount should have only the permissions required by the build.

For example:

```text
Controller
SA: jenkins
        |
        | creates Agent Pod
        v
Agent Pod
SA: jenkins-agent
        |
        | executes build
        v
Kubernetes resources
```

---

# 15. Create a Dedicated Agent ServiceAccount

For production-style separation:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: jenkins-agent
  namespace: jenkins
```

Apply:

```bash
kubectl apply -f jenkins-agent-sa.yaml
```

Then configure the Pod Template:

```text
Service Account:
jenkins-agent
```

This is preferable when your pipelines need Kubernetes permissions.

---

# 16. Jenkinsfile Using Kubernetes Agent

For the first test, use:

```groovy
pipeline {
    agent {
        label 'linux-k8s'
    }

    stages {

        stage('Hello') {
            steps {
                echo 'Hello World'
            }
        }

    }
}
```

The important part is:

```groovy
agent {
    label 'linux-k8s'
}
```

This tells Jenkins:

> Find a node/Pod Template matching the `linux-k8s` label.

---

# 17. What Happens When the Pipeline Starts?

Jenkins sees:

```groovy
label 'linux-k8s'
```

Then:

```text
Pipeline
   |
   v
Find node with label linux-k8s
   |
   v
Kubernetes Cloud
   |
   v
Pod Template
   |
   | label = linux-k8s
   v
Create Pod
   |
   v
linux-k8s-xxxxx
   |
   v
jnlp container
   |
   v
Jenkins Agent connects
   |
   v
Node becomes ONLINE
   |
   v
Pipeline executes
```

---

# 18. Watch the Agent Pod

Run:

```bash
kubectl get pods -n jenkins -w
```

Start the Jenkins Pipeline.

You should see:

```text
NAME                    READY   STATUS
jenkins-0               2/2     Running
linux-k8s-xxxxx         0/1     Pending
linux-k8s-xxxxx         0/1     ContainerCreating
linux-k8s-xxxxx         1/1     Running
```

After the agent connects, Jenkins should show:

```text
linux-k8s-xxxxx
Online
```

---

# 19. Very Important: Running Does Not Mean Jenkins Agent Is Online

Kubernetes might show:

```text
linux-k8s-xxxxx   1/1   Running
```

while Jenkins shows:

```text
linux-k8s-xxxxx is offline
```

These mean different things.

Kubernetes:

```text
Pod = Running
```

means the container process is running.

Jenkins:

```text
Agent = Offline
```

means Jenkins has not established the agent communication channel.

Therefore:

```text
Pod Running
     ≠
Jenkins Agent Online
```

---

# 20. Troubleshooting an Offline Agent

If the Pod is running but Jenkins says:

```text
Agent is offline
```

first check the Pod:

```bash
kubectl get pod -n jenkins
```

Then:

```bash
kubectl describe pod linux-k8s-xxxxx -n jenkins
```

Check the agent logs:

```bash
kubectl logs linux-k8s-xxxxx -n jenkins
```

If the Pod has multiple containers:

```bash
kubectl get pod linux-k8s-xxxxx -n jenkins \
  -o jsonpath='{.spec.containers[*].name}'
```

Then inspect the `jnlp` container:

```bash
kubectl logs linux-k8s-xxxxx \
  -n jenkins \
  -c jnlp
```

This is usually the most useful troubleshooting command.

---

# 21. Check the Agent Container

Verify:

```bash
kubectl get pod linux-k8s-xxxxx -n jenkins \
  -o jsonpath='{.spec.containers[*].name}'
```

You should have:

```text
jnlp
```

Check the image:

```bash
kubectl get pod linux-k8s-xxxxx -n jenkins \
  -o jsonpath='{.spec.containers[*].image}'
```

You should see:

```text
jenkins/inbound-agent:latest
```

---

# 22. Check the Agent Command

Run:

```bash
kubectl get pod linux-k8s-xxxxx -n jenkins \
  -o jsonpath='{.spec.containers[*].command}'
```

And:

```bash
kubectl get pod linux-k8s-xxxxx -n jenkins \
  -o jsonpath='{.spec.containers[*].args}'
```

If you manually configured:

```text
sleep
```

or another process for the `jnlp` container, remove it.

The Jenkins plugin should manage the agent startup.

---

# 23. Jenkins Agent Service

The Jenkins Helm chart normally creates an agent Service such as:

```text
service/jenkins-agent
```

Check:

```bash
kubectl get svc -n jenkins
```

Example:

```text
NAME             TYPE        CLUSTER-IP
jenkins          ClusterIP   10.x.x.x
jenkins-agent    ClusterIP   10.x.x.x
```

The agent Service commonly exposes:

```text
50000/TCP
```

Check:

```bash
kubectl describe svc jenkins-agent -n jenkins
```

---

# 24. Agent Communication

The browser uses:

```text
Browser
   |
   v
NGINX Ingress
   |
   v
Jenkins Service :8080
```

The Jenkins agent needs to communicate with the Jenkins Controller.

Conceptually:

```text
Agent Pod
   |
   v
Jenkins Controller
   |
   v
Agent communication channel
```

Do not assume that because the Jenkins UI works through:

```text
jenkins.localtest.me
```

the agent can necessarily reach the same hostname.

The agent is running inside Kubernetes.

---

# 25. Internal Jenkins DNS

Inside the cluster, the Jenkins Service can be reached using:

```text
jenkins
```

or:

```text
jenkins.jenkins.svc.cluster.local
```

For example:

```text
Agent Pod
   |
   v
jenkins.jenkins.svc.cluster.local
   |
   v
Jenkins Service
   |
   v
Jenkins Controller
```

This is generally preferable for internal cluster communication.

---

# 26. Test Connectivity From the Agent

If the agent container has `curl`:

```bash
kubectl exec -it linux-k8s-xxxxx \
  -n jenkins \
  -c jnlp \
  -- curl -v http://jenkins:8080/login
```

You should receive an HTTP response.

The test does not need to return a Jenkins page successfully; the important point is that the network connection works.

---

# 27. Check Jenkins URL

Go to:

```text
Manage Jenkins
    ↓
System
```

Check:

```text
Jenkins URL
```

For external browser access:

```text
http://jenkins.localtest.me/
```

However, make sure the Jenkins agent can reach the configured Jenkins URL.

A common problem is:

```text
Browser
   |
   v
jenkins.localtest.me
   |
   v
Ingress
   |
   v
Jenkins
```

works from the host, while:

```text
Agent Pod
   |
   v
jenkins.localtest.me
   |
   v
❌ unreachable
```

does not work.

---

# 28. Agent in a Different Namespace

The Jenkins Controller and Jenkins Agent do not have to be in the same namespace.

Example:

```text
namespace: jenkins

Jenkins Controller
       |
       |
       | Kubernetes API
       |
       v

namespace: build-agents

Agent Pod
Agent Pod
Agent Pod
```

Create:

```bash
kubectl create namespace build-agents
```

---

# 29. RBAC for Different Agent Namespace

The Controller's ServiceAccount belongs to:

```text
jenkins
```

But the Role is created in:

```text
build-agents
```

Example:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: jenkins-agent
  namespace: build-agents

rules:
  - apiGroups:
      - ""
    resources:
      - pods
      - pods/exec
      - pods/log
      - secrets
      - configmaps
    verbs:
      - get
      - list
      - watch
      - create
      - delete
      - update
      - patch

---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: jenkins-agent
  namespace: build-agents

subjects:
  - kind: ServiceAccount
    name: jenkins
    namespace: jenkins

roleRef:
  kind: Role
  name: jenkins-agent
  apiGroup: rbac.authorization.k8s.io
```

Notice:

```yaml
Role namespace:
build-agents
```

but:

```yaml
ServiceAccount namespace:
jenkins
```

This grants the Jenkins Controller permission to manage Pods in `build-agents`.

---

# 30. Verify Cross-Namespace RBAC

Run:

```bash
kubectl auth can-i create pods \
  --as=system:serviceaccount:jenkins:jenkins \
  -n build-agents
```

Expected:

```text
yes
```

---

# 31. Controller ServiceAccount vs Agent ServiceAccount

This distinction is extremely important.

### Controller

```text
Jenkins Controller
        |
        v
ServiceAccount: jenkins
```

The Controller's ServiceAccount needs permissions to:

```text
create Pods
delete Pods
get Pods
watch Pods
get Pod logs
exec into Pods
```

### Agent

```text
Agent Pod
    |
    v
ServiceAccount: jenkins-agent
```

The Agent's ServiceAccount determines what the actual build can do.

For example, if a pipeline runs:

```bash
kubectl apply -f deployment.yaml
```

then the Agent's ServiceAccount needs the required Kubernetes permissions.

Do not automatically give the Controller `cluster-admin`.

---

# 32. Example Agent ServiceAccount

Create:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: jenkins-agent
  namespace: build-agents
```

Then configure the Pod Template:

```text
Service Account:
jenkins-agent
```

Only give this ServiceAccount the permissions required by the pipeline.

---

# 33. Multiple Agent Types

You can create different Pod Templates.

Example:

```text
Jenkins Kubernetes Cloud
        |
        +---- linux-k8s
        |       └── General Linux builds
        |
        +---- kubectl-agent
        |       └── Kubernetes deployments
        |
        +---- terraform-agent
        |       └── Terraform
        |
        +---- python-agent
                └── Python builds
```

Example labels:

```text
linux-k8s
kubectl-agent
terraform-agent
python-agent
```

Then a Jenkinsfile can select the appropriate agent:

```groovy
pipeline {
    agent {
        label 'terraform-agent'
    }

    stages {
        stage('Terraform') {
            steps {
                sh 'terraform version'
            }
        }
    }
}
```

---

# 34. Multiple Containers in One Agent Pod

A Kubernetes agent Pod can contain multiple containers.

Example:

```text
Agent Pod
│
├── jnlp
│
├── kubectl
│
├── terraform
│
└── helm
```

The `jnlp` container runs the Jenkins agent.

The other containers provide build tools.

Example:

```yaml
apiVersion: v1
kind: Pod
spec:
  containers:

    - name: jnlp
      image: jenkins/inbound-agent:latest

    - name: kubectl
      image: bitnami/kubectl:latest

    - name: terraform
      image: hashicorp/terraform:latest

    - name: helm
      image: alpine/helm:latest
```

A Pipeline can select the appropriate container.

Example:

```groovy
container('terraform') {
    sh 'terraform version'
}
```

---

# 35. Jenkinsfile With Multiple Containers

Example:

```groovy
pipeline {

    agent {
        label 'linux-k8s'
    }

    stages {

        stage('Terraform') {
            steps {
                container('terraform') {
                    sh 'terraform version'
                }
            }
        }

        stage('Kubernetes') {
            steps {
                container('kubectl') {
                    sh 'kubectl version --client'
                }
            }
        }

    }
}
```

Architecture:

```text
                   Agent Pod
                      |
          +-----------+-----------+
          |           |           |
          v           v           v
         jnlp      terraform    kubectl
          |           |           |
          |           |           |
       Jenkins      Terraform    kubectl
       Agent         commands    commands
```

---

# 36. Dynamic Agent Lifecycle

The major advantage of Kubernetes agents is that they are ephemeral.

Example:

```text
Build #1 starts
      |
      v
Create Agent Pod
      |
      v
Run Build #1
      |
      v
Delete Agent Pod


Build #2 starts
      |
      v
Create NEW Agent Pod
      |
      v
Run Build #2
      |
      v
Delete Agent Pod
```

You don't need to maintain permanent build servers.

---

# 37. Common Error: Waiting for Next Available Executor

If Jenkins shows:

```text
Still waiting to schedule task
Waiting for next available executor
```

check:

### 1. Label

Pipeline:

```groovy
label 'linux-k8s'
```

Pod Template:

```text
Labels:
linux-k8s
```

They must match.

### 2. Kubernetes Cloud

Verify the Kubernetes Cloud is configured and connected.

### 3. Pod Template

Verify the Pod Template is enabled and has the correct namespace and label.

### 4. RBAC

```bash
kubectl auth can-i create pods \
  --as=system:serviceaccount:jenkins:jenkins \
  -n jenkins
```

### 5. Agent Pod

```bash
kubectl get pods -n jenkins
```

If no agent Pod is created, the issue is likely Jenkins Cloud/Pod Template configuration.

---

# 38. Common Error: Agent Pod Running But Offline

Example:

```text
Pod:
linux-k8s-xxxxx   1/1   Running

Jenkins:
linux-k8s-xxxxx is offline
```

This means:

```text
Kubernetes Pod = Running
Jenkins Agent = Not Connected
```

Check:

```bash
kubectl logs linux-k8s-xxxxx -n jenkins -c jnlp
```

Check:

```text
Inject Jenkins agent in agent container:
YES
```

Check:

```text
Container:
jnlp
```

Check:

```text
Image:
jenkins/inbound-agent:latest
```

Leave:

```text
Command:
EMPTY
```

and:

```text
Arguments:
EMPTY
```

Then verify Jenkins connectivity.

---

# 39. Common Error: Pod Stuck Pending

If:

```text
linux-k8s-xxxxx   0/1   Pending
```

run:

```bash
kubectl describe pod linux-k8s-xxxxx -n jenkins
```

Look at:

```text
Events:
```

Possible causes:

```text
Insufficient CPU
Insufficient memory
Node affinity
Node selector
Taints/tolerations
ResourceQuota
PVC problems
ImagePull problems
```

---

# 40. Common Error: ImagePullBackOff

Check:

```bash
kubectl describe pod linux-k8s-xxxxx -n jenkins
```

If you see:

```text
ImagePullBackOff
```

check:

```text
Docker image name
Image registry
ImagePullSecret
Network connectivity
Private registry credentials
```

---

# 41. Recommended First Test

Do not start with Terraform, Docker, Helm, kubectl, etc.

First get this working:

```groovy
pipeline {
    agent {
        label 'linux-k8s'
    }

    stages {
        stage('Hello') {
            steps {
                echo 'Hello World'
            }
        }
    }
}
```

Verify:

```text
Pipeline
   ↓
Kubernetes Cloud
   ↓
Pod Template
   ↓
Create linux-k8s Pod
   ↓
jnlp connects
   ↓
Agent ONLINE
   ↓
Hello World
   ↓
Pod deleted
```

Only after this works should you add additional build containers/tools.

---

# 42. Final Architecture

The complete production-style concept is:

```text
                         Kubernetes Cluster
                                |
             +------------------+------------------+
             |                                     |
             | namespace: jenkins                  |
             |                                     |
             |    Jenkins Controller               |
             |    ServiceAccount: jenkins          |
             |           |                         |
             |           | Kubernetes API          |
             |           |                         |
             +-----------|-------------------------+
                         |
                         v
                  Kubernetes Plugin
                         |
             +-----------+-----------+
             |                       |
             v                       v
     namespace: build-agents   namespace: tools
             |                       |
        +----+----+             +----+----+
        |         |             |         |
        v         v             v         v
      Agent     Agent         Agent     Agent
        |         |             |         |
        v         v             v         v
      Build     Build         Terraform  Kubectl
```

---

# 43. Key Concepts to Remember

### Jenkins Controller

Responsible for:

```text
UI
API
Pipeline orchestration
Job configuration
Scheduling
Credentials
Agent management
```

### Kubernetes Plugin

Responsible for:

```text
Creating Agent Pods
Connecting Jenkins to Kubernetes
Waiting for Agent Pods
Connecting Agents
Removing ephemeral Agents
```

### Agent Pod

Responsible for:

```text
Actually executing Pipeline commands
Running tests
Building applications
Building artifacts
Running deployments
```

### Controller ServiceAccount

Responsible for:

```text
Managing Agent Pods
```

### Agent ServiceAccount

Responsible for:

```text
Permissions required by the actual build
```

---

# 44. The Most Important Flow

Remember this:

```text
Jenkinsfile
     |
     | label = linux-k8s
     v
Kubernetes Cloud
     |
     v
Pod Template
     |
     | label = linux-k8s
     v
Kubernetes API
     |
     v
Create Agent Pod
     |
     v
jnlp container
     |
     | Jenkins agent connection
     v
Jenkins Controller
     |
     v
Agent ONLINE
     |
     v
Execute Pipeline
     |
     v
Pipeline Complete
     |
     v
Delete Agent Pod
```

The critical distinction is:

```text
Controller = orchestrates
Agent      = executes
Kubernetes = dynamically provides Agents
```
