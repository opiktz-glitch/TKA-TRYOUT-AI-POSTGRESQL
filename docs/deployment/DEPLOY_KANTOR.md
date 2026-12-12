# Panduan Deploy Docker Khusus Server Kantor

Konfigurasi ini terpisah dari deployment Vercel maupun `tzserver`, dan dirancang untuk dijalankan langsung dari laptop via Docker context `kantor` (SSH Tailscale) tanpa CI/CD runner.

## File Terkait

- [docker-compose.kantor.yml](../docker-compose.kantor.yml)
- [frontend/Dockerfile.kantor](../frontend/Dockerfile.kantor)
- [frontend/nginx.kantor.conf](../frontend/nginx.kantor.conf)
- [.dockerignore](../.dockerignore)

## Arsitektur Singkat

- **`backend` (`tka_kantor_backend`)**: berjalan internal pada port `8000` (tanpa publish ke port host agar tidak bentrok dengan `portainer` di port `8000`) dan membaca konfigurasi runtime dari `backend/.env` yang aktif mengarah ke database `# SIM SERVER`.
- **`frontend` (`tka_kantor_frontend`)**: dibuild dengan `VITE_API_URL=/`, melayani static build React di port `8089:80`, dan meneruskan `/api/` ke `http://backend:8000`.

## Cara Deploy / Update

1. Pastikan Tailscale di laptop terhubung dan konteks `kantor` aktif:

```powershell
docker --context kantor ps
```

2. Pastikan di `backend/.env` bagian `# SIM SERVER` aktif (`DATABASE_URL` dan `DEMO_DATABASE_URL` mengarah ke database staging kantor, bukan ke database lain).

3. Build & jalankan (atau perbarui) container di server kantor:

```powershell
docker --context kantor compose -f docker-compose.kantor.yml up -d --build
```

4. Pantau status & log:

```powershell
docker --context kantor compose -f docker-compose.kantor.yml ps
docker --context kantor compose -f docker-compose.kantor.yml logs -f
```

5. Menghentikan container:

```powershell
docker --context kantor compose -f docker-compose.kantor.yml down
```

> **Catatan Keamanan & Port:** Jika akses hanya melalui Cloudflare Tunnel di host server kantor (tanpa akses langsung via IP Tailscale), ubah mapping port di `docker-compose.kantor.yml` dari `"8089:80"` menjadi `"127.0.0.1:8089:80"`.
