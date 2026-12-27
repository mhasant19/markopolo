# Deployment

The service runs on one server with Docker. Run every command from `part_a/api/` on that server,
where the `.env` is. The Dockerfiles and compose files are in `part_a/deploy/`.

```mermaid
flowchart LR
    Internet --> Proxy
    Proxy --> Web[Web app]
    Proxy --> App
    App --> PostgreSQL
    App --> Payments[Payment mock]
    App --> Models[Model providers]
```

Only the proxy can be reached from the internet. It adds HTTPS. The address itself opens the web
app, which is static files without any secret. Every other path, such as `/webhook` and `/admin`,
goes to the app, which checks the webhook key and the admin passwords itself. The web app calls
the same endpoints under `/api`.

## First start

1. Point a domain at the server, and open the ports 80 and 443.
2. Clone the repository on the server.
3. Copy `.env.production.example` to `.env` and fill in every value. `SITE_ADDRESS` is the
   domain. The file never leaves the server.
4. Start the stack, and load the client's brands, policies and orders once:

```sh
docker compose -f ../deploy/docker-compose.prod.yaml up -d --build --wait
docker compose -f ../deploy/docker-compose.prod.yaml run --rm setup
curl https://your-domain/health
```

The web app is then at `https://your-domain/`.

Running `setup` again changes nothing. A new brand is added with
`docker compose -f ../deploy/docker-compose.prod.yaml exec app python cli.py create-tenant <name>`.

## A release

```sh
git pull
RELEASE=$(git rev-parse --short HEAD) docker compose -f ../deploy/docker-compose.prod.yaml up -d --build --wait
```

- Run the checks and the eval before a release. See "Checks" in the development guide.
- `RELEASE` names the images of the app and the web app, so those of every earlier release stay
  on the server.
- The app applies new migrations when it starts. `--wait` fails when the new app does not
  become healthy.
- A message or refund that the restart interrupts is finished when the app is up again.

## A rollback

```sh
RELEASE=<commit of the earlier release> docker compose -f ../deploy/docker-compose.prod.yaml up -d --no-build --wait
```

This starts the images that were built for that release, in a few seconds. It does not undo a
migration. A release whose migration removes or renames something needs its own way back.

It also needs the images of both the app and the web app. A release from before the web app was
added has only the first, so this command cannot go back to it.

## Known limits

- There is one app container, because it also runs the refund worker. A release therefore
  has a few seconds in which the proxy answers 502.
- The payment mock keeps its refunds in memory. Restarting it makes it forget what it paid.
- Nothing backs up the database volume.
- Anyone can open the web app. It shows only the page to log in until a secret is given, and the
  API checks that secret on every request.
