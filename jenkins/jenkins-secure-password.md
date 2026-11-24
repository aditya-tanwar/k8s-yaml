# Securing the Jenkins Admin Password

Keep the password out of the values file and put it in a Kubernetes Secret that the chart reads. The Jenkins chart supports this through `controller.admin.existingSecret`.

## 1. Create the Secret (not stored in git)

```bash
kubectl create secret generic jenkins-admin-creds -n jenkins \
  --from-literal=jenkins-admin-user=admin \
  --from-literal=jenkins-admin-password="$(openssl rand -base64 24)"
```

The `openssl` call generates a random password. If you'd rather choose your own, put it in the `--from-literal` value instead, ideally with a leading space on the command so your shell doesn't save it to history.

## 2. Point the chart at it

In `jenkins-values.yaml`:

```yaml
controller:
  admin:
    existingSecret: jenkins-admin-creds
    userKey: jenkins-admin-user
    passwordKey: jenkins-admin-password
```

No password is left in the file.

## 3. Apply it

```bash
helm upgrade jenkins jenkins/jenkins -n jenkins -f jenkins-values.yaml
```

## 4. Read it back when you need to log in

```bash
kubectl get secret jenkins-admin-creds -n jenkins -o jsonpath='{.data.jenkins-admin-password}' | base64 -d
```

## Beyond that

- **Weak passwords:** `jenkins` is a weak password. If you only use this locally behind `jenkins.localtest.me`, that's tolerable. Don't expose it with that password.
- **Secrets are only base64-encoded:** restrict who can read secrets in the `jenkins` namespace. The RBAC in `jenkins-permission-k8s.yaml` gives the Jenkins service account access to secrets in `jenkins-workers`, and `kubernetes_run_perm.yaml` grants `cluster-admin` to the `default` service account in `jenkins-workers`. Any pod running there can read every secret in the cluster. Tighten that.
- **Shared or production use:** use an external secret manager (External Secrets Operator with Vault or AWS Secrets Manager), or Sealed Secrets or SOPS if you need the secret in git.
- **Rotating the password later:** the admin password is also stored in Jenkins home on the persistent volume. After updating the Secret you may need to restart the pod, or change it in the Jenkins UI too.
