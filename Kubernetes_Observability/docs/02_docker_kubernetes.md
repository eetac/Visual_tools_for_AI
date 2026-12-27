# 2. Docker and Kubernetes: concepts and installation

## 2.1. What is Docker?

Docker allows you to package an application along with its dependencies and the configuration needed to run it. An **image** is an immutable template from which containers are created. A **container** is a running instance of this image. The Dockerfile describes the build instructions: base image, working directory, package installation, code copying, and boot order.

Unlike installing all application dependencies directly into the operating system, the container provides an isolated and more reproducible environment. The containers share the kernel of the system they run on, for example in macOS, Docker Desktop uses a virtual machine Linux to run the Linux containers. An agent image does not include the Ollama model, only the client and the code that queries it.

## 2.2. What is Kubernetes?

Kubernetes is a container orchestration system. Docker allows you to build and run containers, while Kubernetes allows you to declare how they should run, maintain a set number of replicas, provide a network for them, and recover services when failures occur.

The cluster consists of a control plane, which maintains the desired state, and one or more nodes that run the workloads. In this practice everything runs on a local node.

| Concept   | Description                                                                                               |
| ---------- | -------------------------------------------------------------------------------------------------------- |
| Node       | Machine that runs the Pods.                                                                            |
| Pod        | Minimum deployment unit. Contains one or more containers that share network and other resources. |
| Deployment | Declare the number of replicas and the template of the Pods. Allows updates and self-healing.       |
| ReplicaSet | Holds the number of Pods requested by Deployment.                                                        |
| Service    | Stable access point to a set of Pods identified by tags.                                    |
| Namespace  | Logical space to group resources. Agents are in `default` and collectors in `kube-system`.           |
| ConfigMap  | Non-secret configuration that can be mounted as a file.                                                  |
| DaemonSet  | Run a Pod on each selected node (useful for collecting local logs and metrics).                     |
| HPA        | Horizontal Pod Autoscaler: Scale replicas according to metrics.                                            |
| RBAC       | Role-based access control. Determines which resources a component can query.                      |

Kubernetes compares the actual state with the declared one. If a Deployment requests a replica and the Pod is removed, the controller creates a new one. Pods can change their name and IP address, but the Service keeps a stable DNS name.

## 2.3. Installing Docker Desktop and activating Kubernetes

The exercise uses Docker Desktop with Linux containers and a local Kubernetes cluster. Docker Engine without Docker Desktop does not necessarily provide this cluster or the DNS `host.docker.internal`. You need to download the appropriate version for your computer from [Docker Desktop](https://www.docker.com/products/docker-desktop/) and check the virtualization requirements. The manifests are intended for a local Linux cluster, also when the host system is Windows.

**macOS:** download the DMG of the correct architecture, open it and drag Docker to Applications. Open it from the Finder or with:

```bash
open -a Docker
```

**Linux:** check distro compatibility, KVM and Docker Desktop requirements in [the official documentation](https://docs.docker.com/desktop/setup/install/linux/). First setup the Docker package repository following the official guide. Download the official DEB from Downloads (adjust the name and path if different) and run:

```bash
cd ~/Downloads
sudo apt update
sudo apt install ./docker-desktop-amd64.deb
sudo apt install git curl
systemctl --user start docker-desktop
```

Docker Desktop uses context Docker `desktop-linux`. Check it with `docker context ls` and if necessary `docker context use desktop-linux` before building the images.

**Windows:** in a terminal with administrator permissions, if WSL 2 is not already installed, run:

```powershell
wsl --install
```

Restart if prompted by Windows. Check `wsl --status` and update with `wsl --update` if necessary.

Install Docker Desktop with the official installer.

Open Docker Desktop from the Start menu, select the WSL 2 engine and use Linux containers. Open PowerShell 7 (`pwsh`) to follow the instructions in the manual. After installing the tools you may need to open a new terminal for the PATH to load. Check `py -3.12 --version` and `git --version`. WSL 2 is the engine of Docker Desktop, but the monitor of Ollama runs on Windows if Ollama runs on Windows.

Once installed on any operating system, do the following:

1. Open Docker Desktop.
2. In versions with the Kubernetes view, select **Kubernetes → Create cluster** and choose **kubeadm (one node)**. In previous versions, enable **Enable Kubernetes** in **Settings → Kubernetes** and apply the changes.

   The exercise uses kubeadm because local images can be used with the observed runtime configuration. With kind or a remote cluster you may need to import the images to the nodes or publish them to a registry.

3. Open a terminal and check the installation:

   ```bash
   docker --version
   docker info
   kubectl version --client
   kubectl config current-context
   kubectl get nodes -o wide
   ```

The expected context is `docker-desktop` and the node should appear as `Ready`.

## 2.4. First check with Docker

The following example allows the Docker engine to be checked before moving to Kubernetes. It is a reproducible introductory example, the resource names in this section are proposed to avoid conflicts with agents. The commands are common, but note that in Windows replace `curl` with `curl.exe` (URL can also be opened in the browser).

```bash
docker run --rm hello-world
docker run -d --name nginx-demo -p 8080:80 nginx:alpine
docker ps
curl --fail http://localhost:8080
docker logs nginx-demo
docker stop nginx-demo
docker rm nginx-demo
```

The `-p 8080:80` option maps port 8080 on the host system to port 80 on the container. If the container is stopped, it stops responding. Docker does not automatically create a new one in this example. This allows you to see the difference with the declarative handling of Kubernetes.
