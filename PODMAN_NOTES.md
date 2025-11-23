# Podman Usage Notes

## Overview

This project is fully compatible with Podman as an alternative to Docker. All `docker-compose` commands can be replaced with `podman-compose`.

## Installation

### Install Podman

```bash
# macOS
brew install podman

# Linux (Fedora/RHEL)
sudo dnf install podman

# Linux (Ubuntu/Debian)
sudo apt-get install podman
```

### Install podman-compose

```bash
pip install podman-compose
```

## Command Equivalents

| Docker Command | Podman Command |
|----------------|----------------|
| `docker-compose up -d` | `podman-compose up -d` |
| `docker-compose ps` | `podman-compose ps` |
| `docker-compose logs -f` | `podman-compose logs -f` |
| `docker-compose down` | `podman-compose down` |
| `docker-compose build` | `podman-compose build` |
| `docker-compose exec <service> <cmd>` | `podman-compose exec <service> <cmd>` |

## Quick Start with Podman

```bash
# 1. Clone and navigate to project
cd ai-agent-management-system

# 2. Create .env file
cp .env.example .env
# Edit .env and add your API keys and passwords

# 3. Start all services
podman-compose up -d

# 4. Check status
podman-compose ps

# 5. View logs
podman-compose logs -f

# 6. Stop services
podman-compose down
```

## Podman-Specific Considerations

### Rootless Mode
Podman can run in rootless mode (without sudo), which is more secure:
```bash
# No sudo needed!
podman-compose up -d
```

### Port Binding in Rootless Mode
If you're running Podman in rootless mode and encounter port binding issues with ports < 1024, you can:

1. Use ports >= 1024 (already done in this project)
2. Or configure port forwarding:
```bash
sudo sysctl net.ipv4.ip_unprivileged_port_start=80
```

### Volume Permissions
Podman handles volume permissions differently. If you encounter permission issues:

```bash
# Option 1: Use :Z flag for SELinux contexts (Linux only)
# Already handled in docker-compose.yml where needed

# Option 2: Check volume ownership
podman volume inspect <volume_name>
```

### Network Compatibility
The `bridge` network driver in docker-compose.yml works with Podman. No changes needed.

### Health Checks
All health checks in docker-compose.yml are compatible with Podman.

## Troubleshooting

### Issue: "command not found: podman-compose"
**Solution:** Install podman-compose via pip:
```bash
pip install podman-compose
```

### Issue: Port already in use
**Solution:** Check what's using the port:
```bash
# macOS/Linux
lsof -i :8000
# or
netstat -tuln | grep 8000
```

### Issue: Permission denied on volumes
**Solution:** Ensure proper permissions:
```bash
# Check volume location
podman volume inspect postgres_data

# Fix permissions if needed (Linux)
sudo chown -R $(id -u):$(id -g) ~/.local/share/containers/storage/volumes/
```

### Issue: Services can't communicate
**Solution:** Verify network:
```bash
podman network ls
podman network inspect agent-network
```

## Performance Notes

- Podman generally has similar performance to Docker
- Rootless mode may have slight overhead but provides better security
- For production, consider using Podman with systemd for service management

## Additional Resources

- [Podman Documentation](https://docs.podman.io/)
- [podman-compose GitHub](https://github.com/containers/podman-compose)
- [Migrating from Docker to Podman](https://podman.io/getting-started/migration)

## Security Benefits of Podman

1. **Rootless by default**: No daemon running as root
2. **No daemon**: Each container runs as a child process
3. **SELinux integration**: Better security on Linux systems
4. **User namespaces**: Better isolation between containers and host

## Verification

To verify everything is working correctly with Podman:

```bash
# 1. Start services
podman-compose up -d

# 2. Check all services are healthy
podman-compose ps

# 3. Test API Gateway
curl http://localhost:8000/health

# 4. Test Web UI
open http://localhost:3000

# 5. View logs for any issues
podman-compose logs -f
```

## Notes

- All security improvements from task 13 apply equally to Podman
- Internal services are not exposed publicly (same as Docker setup)
- All passwords must be set in .env file (no defaults)
- Network isolation works the same way in Podman
