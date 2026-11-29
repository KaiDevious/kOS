# kOS Setup Options and User-Data Safety

The setup script is designed to apply kOS branding while preserving existing user preferences by default.

## Default behavior

- Preserve the currently installed audio stack (including PipeWire).
- Skip Wine/i386 and the optional media/filesystem package bundle.
- Preserve the user's current Plasma favorites.
- Preserve an existing `~/.zshrc`.
- Keep the user's current login shell.

## Explicit opt-ins

Pass an option through sudo when running the setup script:

```sh
sudo KOS_USE_PULSEAUDIO=1 bash scripts/kos-setup.sh
sudo KOS_INSTALL_EXTRAS=1 bash scripts/kos-setup.sh
sudo KOS_RESET_FAVORITES=1 bash scripts/kos-setup.sh
sudo KOS_SET_ZSH_DEFAULT=1 bash scripts/kos-setup.sh
```

- `KOS_USE_PULSEAUDIO=1`: install PulseAudio and disable PipeWire/WirePlumber global user units. Use only when a specific VM or device requires it.
- `KOS_INSTALL_EXTRAS=1`: install Wine (including i386 on amd64), Winetricks from the distribution package, Apple-device, media, and filesystem tools. This is large and architecture-dependent.
- `KOS_RESET_FAVORITES=1`: back up the KActivities database, attempt to stop its daemon cleanly, then replace favorites with the kOS default set. If the daemon does not stop, the database is left unchanged.
- `KOS_SET_ZSH_DEFAULT=1`: change the target user's login shell to zsh. An existing `.zshrc` is never overwritten.

These switches are independent. Leave them unset to retain the conservative defaults.
