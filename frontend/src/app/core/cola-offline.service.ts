import { HttpClient } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { API_URL } from './config';

export interface Pendiente {
  clave: string;
  url: string;
  cuerpo: any;
  usuario: string;
  fecha: string;
  error?: string;
}

const LLAVE = 'sgi_pendientes';

/** Cola local de ingresos y salidas registrados sin conexión (#34). Se envían en orden al volver la red. */
@Injectable({ providedIn: 'root' })
export class ColaOfflineService {
  private http = inject(HttpClient);
  readonly pendientes = signal<Pendiente[]>(this.leer());
  readonly enLinea = signal(navigator.onLine);
  private enviando = false;

  constructor() {
    window.addEventListener('online', () => { this.enLinea.set(true); this.sincronizar(); });
    window.addEventListener('offline', () => this.enLinea.set(false));
    setInterval(() => this.sincronizar(), 30000); // por si el servidor volvió sin cambiar la red
  }

  private usuarioActual(): string {
    try { return JSON.parse(localStorage.getItem('sgi_usuario') || 'null')?.email ?? ''; } catch { return ''; }
  }

  private leer(): Pendiente[] {
    try { return JSON.parse(localStorage.getItem(LLAVE) || '[]'); } catch { return []; }
  }

  private escribir(lista: Pendiente[]) {
    localStorage.setItem(LLAVE, JSON.stringify(lista));
    this.pendientes.set(lista);
  }

  guardar(url: string, cuerpo: any) {
    this.escribir([...this.leer(), {
      clave: cuerpo.clave_cliente, url, cuerpo, usuario: this.usuarioActual(), fecha: new Date().toISOString(),
    }]);
  }

  descartar(clave: string) {
    this.escribir(this.leer().filter((p) => p.clave !== clave));
  }

  reintentar(clave: string) {
    this.escribir(this.leer().map((p) => (p.clave === clave ? { ...p, error: undefined } : p)));
    this.sincronizar();
  }

  async sincronizar() {
    if (this.enviando || !navigator.onLine || !localStorage.getItem('sgi_token')) return;
    this.enviando = true;
    try {
      for (const p of this.leer()) {
        // solo envía lo que registró este mismo usuario; lo rechazado espera revisión
        if (p.error || p.usuario !== this.usuarioActual()) continue;
        try {
          await firstValueFrom(this.http.post(p.url, p.cuerpo, { headers: { 'X-Sincronizando': '1' } }));
          this.descartar(p.clave);
        } catch (e: any) {
          if (e.status === 0 || e.status === 401 || e.status >= 500) break; // se reintenta más tarde
          const motivo = Array.isArray(e.error) ? e.error.join(' ') : e.error?.detail || JSON.stringify(e.error);
          this.escribir(this.leer().map((x) => (x.clave === p.clave ? { ...x, error: motivo } : x)));
        }
      }
    } finally {
      this.enviando = false;
    }
  }

  estaConectado(url: string): boolean {
    return navigator.onLine && url.startsWith(API_URL);
  }
}
