# 2. Docker i Kubernetes: conceptes i instal·lació

## 2.1. Què és Docker?

Docker permet empaquetar una aplicació juntament amb les seves dependències i la configuració necessària per executar-la. Una **imatge** és una plantilla immutable a partir de la qual es creen contenidors. Un **contenidor** és una instància en execució d'aquesta imatge. El Dockerfile descriu les instruccions de construcció: imatge base, directori de treball, instal·lació de paquets, còpia del codi i ordre d'arrencada.

A diferència d'instal·lar totes les dependències de l'aplicació directament al sistema operatiu, el contenidor proporciona un entorn aïllat i més reproduïble. Els contenidors comparteixen el nucli del sistema on s'executen, per exemple, a macOS, Docker Desktop utilitza una màquina virtual Linux per executar els contenidors Linux. La imatge d'un agent no inclou el model d'Ollama, només inclou el client i el codi que el consulta.

## 2.2. Què és Kubernetes?

Kubernetes és un sistema d'orquestració de contenidors. Docker permet construir i executar contenidors, mentre que Kubernetes permet declarar com s'han d'executar, mantenir-ne un nombre determinat de rèpliques, proporcionar-los una xarxa i recuperar serveis quan es produeixen fallades.

El clúster està format per un pla de control, que manté l'estat desitjat i un o més nodes que executen les càrregues de treball. En aquesta pràctica tot s'executa en un node local.

| Concepte   | Descripció                                                                                               |
| ---------- | -------------------------------------------------------------------------------------------------------- |
| Node       | Màquina que executa els Pods.                                                                            |
| Pod        | Unitat mínima de desplegament. Conté un o diversos contenidors que comparteixen xarxa i altres recursos. |
| Deployment | Declara el nombre de rèpliques i la plantilla dels Pods. Permet actualitzacions i autorecuperació.       |
| ReplicaSet | Manté el nombre de Pods que demana el Deployment.                                                        |
| Service    | Punt d'accés estable a un conjunt de Pods identificats per etiquetes.                                    |
| Namespace  | Espai lògic per agrupar recursos. Els agents són a `default` i els collectors a `kube-system`.           |
| ConfigMap  | Configuració no secreta que es pot muntar com a fitxer.                                                  |
| DaemonSet  | Executa un Pod en cada node seleccionat (útil per recollir logs i mètriques locals).                     |
| HPA        | Horizontal Pod Autoscaler: ajusta rèpliques segons mètriques.                                            |
| RBAC       | Control d'accés basat en rols. Determina quins recursos pot consultar un component.                      |

Kubernetes compara l'estat real amb el declarat. Si un Deployment demana una rèplica i s'elimina el Pod, el controlador en crea un de nou. Els Pods poden canviar de nom i adreça IP, però el Service manté un nom DNS estable.

## 2.3. Instal·lació de Docker Desktop i activació de Kubernetes

La pràctica utilitza Docker Desktop amb contenidors Linux i un clúster Kubernetes local. Docker Engine sense Docker Desktop no proporciona necessàriament aquest clúster ni el DNS `host.docker.internal`. Cal descarregar la versió corresponent a l'equip des de [Docker Desktop](https://www.docker.com/products/docker-desktop/) i comprovar els requisits de virtualització. Els manifests estan pensats per a un clúster local Linux, també quan el sistema host és Windows.

**macOS:** descarregar el DMG de l'arquitectura correcta, obrir-lo i arrossegar Docker a Applications. Obrir-lo des del Finder o amb:

```bash
open -a Docker
```

**Linux:** comprovar la compatibilitat de la distribució, KVM i els requisits de Docker Desktop a [la documentació oficial](https://docs.docker.com/desktop/setup/install/linux/). Configurar primer el repositori de paquets de Docker seguint la guia oficial. Descarregar el DEB oficial a Downloads (ajustar el nom i la ruta si són diferents) i executar:

```bash
cd ~/Downloads
sudo apt update
sudo apt install ./docker-desktop-amd64.deb
sudo apt install git curl
systemctl --user start docker-desktop
```

Docker Desktop utilitza el context Docker `desktop-linux`. Comprovar-lo amb `docker context ls` i, si és necessari, `docker context use desktop-linux` abans de construir les imatges.

**Windows:** en una terminal amb permisos d'administrador, si WSL 2 encara no està instal·lat, executar:

```powershell
wsl --install
```

Reiniciar si ho demana Windows. Comprovar `wsl --status` i actualitzar amb `wsl --update` si és necessari.

Instal·lar Docker Desktop amb l'instal·lador oficial.

Obrir Docker Desktop des del menú Inici, seleccionar el motor WSL 2 i utilitzar Linux containers. Obrir PowerShell 7 (`pwsh`) per seguir les ordres del manual. Després d'instal·lar les eines pot caldre obrir una terminal nova perquè es carregui el PATH. Comprovar `py -3.12 --version` i `git --version`. WSL 2 és el motor de Docker Desktop, però el monitor d'Ollama s'executa en Windows si Ollama s'executa en Windows.

Un cop s’ha instal·lat a qualsevol sistema operatiu, es fa el següent:

1. Obrir Docker Desktop.
2. A les versions amb la vista Kubernetes, seleccionar **Kubernetes → Create cluster** i triar **kubeadm (un node)**. En versions anteriors, activar **Enable Kubernetes** a **Settings → Kubernetes** i aplicar els canvis.

   La pràctica fa servir kubeadm perquè les imatges locals es poden utilitzar amb la configuració del runtime observada. Amb kind o un clúster remot pot caldre importar les imatges als nodes o publicar-les en un registre.

3. Obrir una terminal i comprovar la instal·lació:

   ```bash
   docker --version
   docker info
   kubectl version --client
   kubectl config current-context
   kubectl get nodes -o wide
   ```

El context esperat és `docker-desktop` i el node ha d'aparèixer com a `Ready`.

## 2.4. Primera comprovació amb Docker

El següent exemple permet comprovar el motor Docker abans de passar a Kubernetes. És un exemple introductori reproduïble, els noms dels recursos d'aquesta secció es proposen per evitar conflictes amb els agents. Les ordres són comunes, però cal tenir en compte que a Windows substituir `curl` per `curl.exe` (també es pot obrir l'URL al navegador).

```bash
docker run --rm hello-world
docker run -d --name nginx-demo -p 8080:80 nginx:alpine
docker ps
curl --fail http://localhost:8080
docker logs nginx-demo
docker stop nginx-demo
docker rm nginx-demo
```

L'opció `-p 8080:80` relaciona el port 8080 del sistema host amb el 80 del contenidor. Si s'atura el contenidor, deixa de respondre. Docker no crea automàticament un nou en aquest exemple. Això permet veure la diferència amb la gestió declarativa de Kubernetes.
