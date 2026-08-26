# E-commerce FACAMP — Flask + PostgreSQL

## Execução local
1. Crie um ambiente virtual: `python -m venv .venv`
2. Ative-o e instale: `pip install -r requirements.txt`
3. Copie `.env.example` para `.env` e ajuste `DATABASE_URL`
4. Execute: `flask --app app init-db`
5. Inicie: `flask --app app run --debug`

## Cloud gratuita
- Crie um PostgreSQL em Neon ou Supabase.
- Copie a string de conexão para `DATABASE_URL`.
- Publique o código em GitHub.
- Faça deploy da aplicação em Render, Railway ou serviço equivalente com plano gratuito disponível.
- Execute o comando de inicialização do banco na primeira publicação.
