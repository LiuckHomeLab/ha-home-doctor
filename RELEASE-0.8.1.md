# Home Doctor 0.8.1

- **Falsi positivi "riferimenti rotti" corretti**: un pattern regex in un template (es. `selectattr('entity_id','match','binary_sensor.allarme_.*')`) non viene più scambiato per un'entità inesistente `binary_sensor.allarme_`, e il tipo di un device trigger (es. `trigger: event.received`, con l'entità vera in `target.entity_id`) non viene più segnalato come entità mancante. I riferimenti veri restano verificati, incluso il target del device trigger.
