# -*- mode: ruby -*-
# vi: set ft=ruby :
#
# VM de desenvolvimento do Datajud ETL.
# Provisiona Ubuntu 22.04 com Docker + Compose e sobe a stack completa
# (PostgreSQL, Redis, migrations, API, worker e interface web).
#
# Uso:
#   vagrant up           # cria a VM e sobe tudo
#   vagrant ssh          # entra na VM
#   vagrant reload       # reinicia (reaplica o encaminhamento de portas)
#   vagrant destroy -f   # remove a VM
#
# Após o 'vagrant up', a interface fica em http://localhost:3000 (porta encaminhada).

Vagrant.configure("2") do |config|
  config.vm.box = "bento/ubuntu-22.04"
  config.vm.hostname = "datajud-etl"

  # ---- Rede ----
  # Encaminha as portas dos serviços para o host (auto_correct evita conflito).
  config.vm.network "forwarded_port", guest: 3000, host: 3000, auto_correct: true  # Interface web
  config.vm.network "forwarded_port", guest: 8000, host: 8000, auto_correct: true  # API
  config.vm.network "forwarded_port", guest: 5432, host: 5432, auto_correct: true  # PostgreSQL
  config.vm.network "forwarded_port", guest: 6379, host: 6379, auto_correct: true  # Redis
  # IP privado para acesso direto (opcional)
  config.vm.network "private_network", ip: "192.168.56.20"

  # ---- Pasta sincronizada ----
  # O projeto (onde está este Vagrantfile) é montado em /vagrant dentro da VM.
  config.vm.synced_folder ".", "/vagrant"

  # ---- Recursos por provider ----
  config.vm.provider "virtualbox" do |vb|
    vb.name = "datajud-etl"
    vb.memory = 2048
    vb.cpus = 2
    vb.customize ["modifyvm", :id, "--ioapic", "on"]
  end

  config.vm.provider "libvirt" do |lv|
    lv.memory = 2048
    lv.cpus = 2
  end

  # ---- Provisionamento: instala Docker e Compose ----
  config.vm.provision "docker-install", type: "shell", privileged: true, inline: <<-SHELL
    set -e
    export DEBIAN_FRONTEND=noninteractive
    if ! command -v docker >/dev/null 2>&1; then
      echo ">> Instalando Docker..."
      apt-get update -y
      apt-get install -y ca-certificates curl
      curl -fsSL https://get.docker.com | sh
    else
      echo ">> Docker já instalado."
    fi
    # Permite ao usuário 'vagrant' usar docker sem sudo
    usermod -aG docker vagrant || true
    systemctl enable docker
    systemctl start docker
    docker --version
    docker compose version
  SHELL

  # ---- Provisionamento: sobe a stack ----
  # 'run: always' para que a stack reinicie a cada 'vagrant up'/'reload'.
  config.vm.provision "stack-up", type: "shell", privileged: true, run: "always", inline: <<-SHELL
    set -e
    cd /vagrant
    # Cria o .env a partir do exemplo (já traz a chave pública do Datajud) se não existir
    if [ ! -f .env ]; then
      echo ">> Criando .env a partir de .env.example"
      cp .env.example .env
    fi
    echo ">> Subindo a stack (build + up)... isso pode levar alguns minutos na primeira vez."
    docker compose up -d --build
    echo ""
    echo "=================================================================="
    echo " Datajud ETL no ar."
    echo "  Interface ... http://localhost:3000"
    echo "  API ......... http://localhost:8000/docs"
    echo "  PostgreSQL .. localhost:5432  (datajud/datajud)"
    echo "  Redis ....... localhost:6379"
    echo ""
    echo "  Logs:   vagrant ssh -c 'cd /vagrant && docker compose logs -f'"
    echo "  Parar:  vagrant ssh -c 'cd /vagrant && docker compose down'"
    echo "=================================================================="
  SHELL
end
