# Kandev configuration

This directory is reserved for future Kandev configuration management. Phase 01 intentionally does not invent or mount an application configuration file. Container lifecycle settings are read from the repository `.env` file or the process environment; see `.env.example`.

Kandev's current upstream documentation supports a read-only `/etc/kandev/config.yaml`, but this project will add one only when a future phase defines and validates the required application settings.
