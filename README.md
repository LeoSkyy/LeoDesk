# 🖥️ LeoDesk - Sistema de Gestão de Chamados Técnicos

## 📌 Descrição do Projeto

O **LeoDesk** é um sistema web desenvolvido para gerenciar chamados técnicos de forma organizada e eficiente.

O projeto surgiu com o objetivo de resolver problemas comuns no suporte técnico, como:
- Falta de organização
- Perda de informações
- Dificuldade de acompanhamento dos atendimentos

A solução proposta é uma plataforma centralizada onde usuários podem abrir chamados e operadores podem gerenciá-los, garantindo controle total do processo.

---

## 🎯 Objetivo

Melhorar a organização, rastreabilidade e eficiência do suporte técnico por meio de um sistema simples, acessível e funcional.

---

## 👥 Tipos de Usuários

- **Usuário:** abre chamados e acompanha o status
- **Operador:** atende e atualiza chamados
- **Administrador:** gerencia usuários e sistema

---

## 🧠 Casos de Uso

- Realizar login
- Criar conta
- Abrir chamado
- Anexar arquivos
- Visualizar chamados
- Atualizar status
- Encerrar chamado
- Filtrar e buscar chamados
- Visualizar dashboard
- Gerar relatórios

---

## ⚙️ Requisitos Funcionais (RF)

- RF01 – Login de usuário  
- RF02 – Cadastro de usuários  
- RF03 – Recuperação de senha  
- RF04 – Criar chamado  
- RF05 – Anexar arquivos  
- RF06 – Visualizar status  
- RF07 – Designar chamado  
- RF08 – Histórico de ações  
- RF09 – Filtros e busca  
- RF10 – Encerrar/Reabrir chamado  
- RF11 – Dashboard  
- RF12 – Relatórios  

---

## 🔒 Requisitos Não Funcionais (RNF)

- RNF01 – Tempo de resposta menor que 3 segundos  
- RNF02 – Suporte a múltiplos usuários  
- RNF03 – Senhas criptografadas (SHA-256)  
- RNF04 – Controle de acesso por perfil  
- RNF05 – Sistema responsivo  
- RNF06 – Disponibilidade de 99%  
- RNF07 – Banco com propriedades ACID  

---

## 📏 Regras de Negócio

- Um chamado deve ter título e descrição obrigatórios  
- Apenas operadores podem alterar o status dos chamados  
- Um chamado só pode ser encerrado após atendimento  
- Usuários só visualizam seus próprios chamados  
- Administradores possuem acesso total ao sistema  

---

## 🔄 Fluxo do Sistema

1. Usuário realiza login  
2. Usuário abre um chamado  
3. Sistema registra a solicitação  
4. Operador assume o chamado  
5. Operador atualiza o status  
6. Chamado é finalizado  
7. Histórico é armazenado  

---

## 🖥️ Tecnologias Utilizadas

- **Backend:** Python + Flask  
- **Frontend:** HTML, CSS, JavaScript  
- **Banco de Dados:** SQLite  
- **Servidor:** XAMPP / Apache  
- **IDE:** Visual Studio Code  

---

## 🧩 Estrutura do Projeto

/static
/templates
/database
/uploads
app.py
README.md


---

## ▶️ Como Executar o Projeto

## ▶️ Como Executar o Projeto

1. Clonar o repositório:

git clone https://github.com/SEU-USUARIO/LeoDesk.git


2. Acessar a pasta:

cd LeoDesk


3. Instalar dependências:

pip install flask


4. Executar o sistema:

python app.py


5. Acessar no navegador:

http://localhost:5000


## 📊 Resultados Esperados

- Organização dos atendimentos  
- Melhor controle dos chamados  
- Histórico completo de ações  
- Maior eficiência no suporte técnico  

---

## 📌 Status do Projeto

🚧 Em desenvolvimento

---

## 👨‍💻 Autor

Projeto desenvolvido por **Leonardo Machado de Oliveira**
