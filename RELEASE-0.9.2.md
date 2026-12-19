# Home Doctor 0.9.2

- **Fix avvio coordinator**: importate in `coordinator.py` le costanti
  `CONF_SETUP_CHECK_ENABLED`, `DEFAULT_SETUP_CHECK_ENABLED`,
  `CONF_HEALTH_CHECK_ENABLED` e `DEFAULT_HEALTH_CHECK_ENABLED`, usate
  dai controlli setup guidato e health check. Nella 0.9.1 la loro
  assenza causava `NameError` durante la scansione e rendeva
  `unavailable` le entità Home Doctor.
- Versioni allineate ovunque: manifest, `FRONTEND_VERSION` e commenti
  versione di pannello e card a 0.9.2.
