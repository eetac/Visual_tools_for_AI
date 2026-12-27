# 3. First Pod, Deployment and Service

## 3.1. Creating a Pod

Create a Pod running Nginx, a simple web server.

```bash
kubectl run nginx-pod --image=nginx:alpine --port=80
kubectl get pods -w
```

When Pod appears as `Running` and `1/1`, press `Ctrl+C` to close live view. Pod continues to run.

```bash
kubectl describe pod nginx-pod
kubectl logs nginx-pod
kubectl port-forward pod/nginx-pod 8080:80
```

Open <http://localhost:8080> or run `curl http://localhost:8080` (macOS/Linux) or `curl.exe http://localhost:8080` (Windows) in another terminal. `port-forward` creates a local tunnel to Pod, not a permanent service. Stop it with `Ctrl+C` and remove the Pod:

```bash
kubectl delete pod nginx-pod
kubectl get pods
```

Since Pod was created individually, there is no Deployment to recreate it.

## 3.2. Creation of a Deployment and a Service

```bash
kubectl create deployment nginx-demo --image=nginx:alpine
kubectl expose deployment nginx-demo --port=80 --target-port=80
kubectl rollout status deployment/nginx-demo
kubectl get deployments,replicasets,pods,services
kubectl port-forward service/nginx-demo 8080:80
```

A Service of type ClusterIP provides an internal access point and selects Pods through their tags. To access it from the host system, port-forward is used. Communication between practice agents will use precisely Services of type ClusterIP.

Stop port-forward and test scaling and autorecovery:

```bash
kubectl scale deployment nginx-demo --replicas=3
kubectl rollout status deployment/nginx-demo
kubectl get pods -l app=nginx-demo
```

Remove one of the Pods listed with `kubectl delete pod NOM_DEL_POD` and observe `kubectl get pods -w`. Deployment creates a new one. This is the self-healing mechanism that will later be tested with AI agents. Finally, remove only the resources from the example:

```bash
kubectl delete service nginx-demo
kubectl delete deployment nginx-demo
```

## 3.3. Declarative configuration with YAML

The above commands are imperative: they tell Kubernetes a specific action. YAML manifests allow the desired state to be defined in a file that can be saved to a repository and reused. For example, `apiVersion`, `kind`, `metadata`, and `spec` identify the resource type, name, and configuration. A manifest can be validated before applying it:

```bash
kubectl apply -f k8s/deployment.yaml --dry-run=server
kubectl apply -f k8s/deployment.yaml
```

These commands will be used from the directories in examples 1 and 2, not from the Nginx directory. Example 3 has separate manifests for agents and Collectors. `kubectl apply` updates existing resources instead of creating a copy each time.
