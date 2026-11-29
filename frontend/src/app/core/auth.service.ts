import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Router } from '@angular/router';
import { tap } from 'rxjs';
import { API_URL } from './config';

export const MINUTOS_INACTIVIDAD = 15;

export type Rol = 'ADMINISTRADOR' | 'JEFE_ALMACEN' | 'OPERARIO' | 'COMPRADOR';

export interface UsuarioSesion {
  id: number;
  email: string;
  first_name: string;
  rol: Rol;
  rol_display: string;
}

@Injectable({ providedIn: 'root' })
export class AuthService {
  private http = inject(HttpClient);
  private router = inject(Router);

  get token(): string | null {
    try { return localStorage.getItem('sgi_token'); } catch { return null; }
  }
  get usuario(): UsuarioSesion | null {
    try { return JSON.parse(localStorage.getItem('sgi_usuario') || 'null'); } catch { return null; }
  }
  get autenticado(): boolean {
    return !!this.token;
  }

  tieneRol(...roles: Rol[]): boolean {
    const u = this.usuario;
    return !!u && roles.includes(u.rol);
  }

  login(email: string, password: string) {
    return this.http.post<any>(`${API_URL}/auth/login`, { email, password }).pipe(
      tap((r) => {
        localStorage.setItem('sgi_token', r.access);
        localStorage.setItem('sgi_refresh', r.refresh);
        this.ultimaActividad = Date.now();
        localStorage.setItem('sgi_usuario', JSON.stringify(r.usuario));
      })
    );
  }

  private ultimaActividad = Date.now();
  private ultimaRenovacion = Date.now();
  private vigilando = false;

  /** Cierra la sesión tras 15 minutos sin actividad y renueva el token mientras se usa. */
  vigilarActividad() {
    if (this.vigilando) return;
    this.vigilando = true;
    for (const evento of ['click', 'keydown', 'pointermove', 'scroll', 'touchstart']) {
      window.addEventListener(evento, () => (this.ultimaActividad = Date.now()), { passive: true });
    }
    setInterval(() => this.revisarSesion(), 30000);
  }

  private revisarSesion() {
    if (!this.autenticado) return;
    if (Date.now() - this.ultimaActividad >= MINUTOS_INACTIVIDAD * 60000) { this.logout(); return; }
    const refresh = localStorage.getItem('sgi_refresh');
    if (refresh && navigator.onLine && Date.now() - this.ultimaRenovacion >= 5 * 60000) {
      this.ultimaRenovacion = Date.now();
      this.http.post<any>(`${API_URL}/auth/refresh`, { refresh }).subscribe({
        next: (r) => localStorage.setItem('sgi_token', r.access),
        error: () => {},
      });
    }
  }

  logout() {
    localStorage.removeItem('sgi_token');
    localStorage.removeItem('sgi_refresh');
    localStorage.removeItem('sgi_usuario');
    this.router.navigate(['/login']);
  }
}