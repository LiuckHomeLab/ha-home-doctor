# Home Doctor 0.7.1

- **Falso positivo "Riferimenti rotti" sui servizi notify**: un
  `notify.*` usato come azione/servizio (es. il gruppo legacy
  `notify.famiglia`, che non è un'entità) o citato in prosa nella
  descrizione/alias dell'automazione non viene più segnalato come
  entità inesistente. Le stringhe `description`/`alias` non sono più
  scansionate come riferimenti. Resta verificato un `notify.*`
  usato come target `entity_id` (es. `notify.send_message`): se
  quell'entità non esiste, la segnalazione resta.
