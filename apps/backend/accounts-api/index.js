'use strict';

// Ponto de entrada: so inicia o servidor. A definicao do app (rotas,
// middlewares) fica em app.js, separada de proposito para os testes
// poderem importar o app sem precisar subir um servidor de verdade.

const { app, waitForDb, SERVICE_NAME } = require('./app');

const PORT = process.env.PORT || 3000;

function log(event, fields = {}) {
  console.log(JSON.stringify({
    level: fields.level || 'info',
    service: SERVICE_NAME,
    event,
    timestamp: new Date().toISOString(),
    ...fields,
  }));
}

waitForDb()
  .then(() => {
    app.listen(PORT, () => log('startup', { port: PORT }));
  })
  .catch((err) => {
    log('startup_error', { error: err.message, level: 'fatal' });
    process.exit(1);
  });
