# 3. Primer Pod, Deployment i Service

## 3.1. Creació d'un Pod

Crear un Pod que executi Nginx, un servidor web senzill.

```bash
kubectl run nginx-pod --image=nginx:alpine --port=80
kubectl get pods -w
```

Quan el Pod aparegui com a `Running` i `1/1`, prémer `Ctrl+C` per tancar la visualització en directe. El Pod continua executant-se.

```bash
kubectl describe pod nginx-pod
kubectl logs nginx-pod
kubectl port-forward pod/nginx-pod 8080:80
```

Obrir <http://localhost:8080> o executar `curl http://localhost:8080` (macOS/Linux) o `curl.exe http://localhost:8080` (Windows) en una altra terminal. `port-forward` crea un túnel local al Pod, no un servei permanent. Aturar-lo amb `Ctrl+C` i eliminar el Pod:

```bash
kubectl delete pod nginx-pod
kubectl get pods
```

Com que el Pod s'ha creat de manera individual, no hi ha cap Deployment que el recreï.

## 3.2. Creació d'un Deployment i un Service

```bash
kubectl create deployment nginx-demo --image=nginx:alpine
kubectl expose deployment nginx-demo --port=80 --target-port=80
kubectl rollout status deployment/nginx-demo
kubectl get deployments,replicasets,pods,services
kubectl port-forward service/nginx-demo 8080:80
```

Un Service de tipus ClusterIP proporciona un punt d'accés intern i selecciona els Pods a través de les seves etiquetes. Per accedir-hi des del sistema host s'utilitza el port-forward. La comunicació entre els agents de la pràctica farà servir precisament Services de tipus ClusterIP.

Aturar el port-forward i provar l'escalat i l'autorecuperació:

```bash
kubectl scale deployment nginx-demo --replicas=3
kubectl rollout status deployment/nginx-demo
kubectl get pods -l app=nginx-demo
```

Eliminar un dels Pods que apareixen a la llista amb `kubectl delete pod NOM_DEL_POD` i observar `kubectl get pods -w`. El Deployment en crea un de nou. Aquest és el mecanisme de self-healing que més endavant es provarà amb els agents d'IA. Finalment, eliminar únicament els recursos de l'exemple:

```bash
kubectl delete service nginx-demo
kubectl delete deployment nginx-demo
```

## 3.3. Configuració declarativa amb YAML

Les ordres anteriors són imperatives: indiquen a Kubernetes una acció concreta. Els manifests YAML permeten definir l'estat desitjat en un fitxer que es pot guardar en un repositori i reutilitzar. Per exemple, `apiVersion`, `kind`, `metadata` i `spec` identifiquen el tipus de recurs, el nom i la seva configuració. Es pot validar un manifest abans d'aplicar-lo:

```bash
kubectl apply -f k8s/deployment.yaml --dry-run=server
kubectl apply -f k8s/deployment.yaml
```

Aquestes ordres s'utilitzaran des dels directoris dels exemples 1 i 2, no des del directori de Nginx. L'exemple 3 disposa de manifests separats per als agents i els Collectors. `kubectl apply` actualitza els recursos existents en lloc de crear-ne una còpia cada vegada.
