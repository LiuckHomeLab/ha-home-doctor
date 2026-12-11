## Home Doctor 0.3.1 — falsi positivi riferimenti rotti

### Correzioni

- Il controllo dei riferimenti rotti nelle automazioni non segnala
  più variabili e attributi dei template come entità inesistenti:
  esempi corretti includono `today.condition`, `today.temperature`,
  `trigger.to_state`, `trigger.entity_id`, `data.action` e
  `item.summary`.
- Nei template vengono riconosciuti solo domini entità Home Assistant
  noti; nomi pacchetto come `com.fracarro` vengono ignorati.
- Le radici template `trigger`, `this`, `repeat` e `namespace`, oltre
  alle variabili definite con `variables` o `response_variable`,
  vengono escluse anche se coincidono con un dominio.
- Hash esadecimali da 32 caratteri e UUID presenti come `entity_id`
  nelle condizioni dispositivo non vengono più trattati come entità.
- Restano segnalati i veri riferimenti rotti, ad esempio
  `light.garage` inesistente e destinatari notifica segnaposto come
  `notify.mobile_app_TUO_TELEFONO`.
