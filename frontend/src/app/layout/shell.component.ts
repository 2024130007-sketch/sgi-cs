import { DatePipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { AuthService, Rol } from '../core/auth.service';
import { ColaOfflineService } from '../core/cola-offline.service';

interface Opcion { ruta: string; texto: string; roles?: Rol[]; grupo: string; }

@Component({
  selector: 'app-shell',
  imports: [DatePipe, RouterOutlet, RouterLink, RouterLinkActive],
  template: `
    <div class="layout">
      <aside class="menu">
        <h2>SGI-CS</h2>
        <p class="usuario">{{ auth.usuario?.email }}</p>
        @for (g of grupos; track g) {
          <h4>{{ g }}</h4>
          @for (o of visibles(g); track o.ruta) {
            <a [routerLink]="o.ruta" routerLinkActive="activo">{{ o.texto }}</a>
          }
        }
        <button class="btn-sec salir" (click)="auth.logout()">Cerrar sesión</button>
      </aside>
      <main class="contenido">
        @if (!cola.enLinea() || cola.pendientes().length) {
          <div class="aviso-red" [class.sin]="!cola.enLinea()">
            <b>{{ cola.enLinea() ? 'En línea' : 'Sin conexión' }} · {{ cola.pendientes().length }} pendiente(s)</b>
            @if (cola.enLinea() && cola.pendientes().length) { <button class="btn-chico" (click)="cola.sincronizar()">Enviar ahora</button> }
            @for (p of cola.pendientes(); track p.clave) {
              <div>{{ p.url.includes('ingresos') ? 'Ingreso' : 'Salida' }} de {{ p.cuerpo.cantidad }} unidad(es) · {{ p.fecha | date: 'dd/MM/yyyy HH:mm' }}
                @if (p.error) {
                  <span class="etiqueta rojo">{{ p.error }}</span>
                  <button class="btn-chico btn-sec" (click)="cola.reintentar(p.clave)">Reintentar</button>
                  <button class="btn-chico btn-peligro" (click)="cola.descartar(p.clave)">Descartar</button>
                }
              </div>
            }
          </div>
        }
        <router-outlet />
      </main>
    </div>
  `,
})
export class ShellComponent {
  auth = inject(AuthService);
  cola = inject(ColaOfflineService);

  constructor() {
    this.cola.sincronizar(); // envía lo que quedó pendiente al abrir la aplicación
    this.auth.vigilarActividad();
  }
  grupos = ['Inventario', 'Compras', 'Datos maestros', 'Reposición', 'Administración'];
  
  private opciones: Opcion[] = [
    { grupo: 'Inventario', ruta: '/stock', texto: 'Consulta de stock' },
    { grupo: 'Inventario', ruta: '/ingresos', texto: 'Registrar ingreso', roles: ['ADMINISTRADOR', 'JEFE_ALMACEN', 'OPERARIO'] },
    { grupo: 'Inventario', ruta: '/salidas', texto: 'Registrar salida', roles: ['ADMINISTRADOR', 'JEFE_ALMACEN', 'OPERARIO'] },
    { grupo: 'Inventario', ruta: '/transferencias', texto: 'Transferencias', roles: ['ADMINISTRADOR', 'JEFE_ALMACEN', 'OPERARIO'] },
    { grupo: 'Inventario', ruta: '/kardex', texto: 'Kardex (movimientos)' },
    { grupo: 'Inventario', ruta: '/trazabilidad', texto: 'Trazabilidad por lote' },
    { grupo: 'Inventario', ruta: '/ajustes', texto: 'Ajuste por conteo físico', roles: ['ADMINISTRADOR', 'JEFE_ALMACEN'] },
    { grupo: 'Inventario', ruta: '/bajas', texto: 'Bajas y devoluciones', roles: ['ADMINISTRADOR', 'JEFE_ALMACEN'] },
    { grupo: 'Inventario', ruta: '/reportes', texto: 'Reportes (PDF y Excel)' },
    { grupo: 'Compras', ruta: '/ordenes-compra', texto: 'Órdenes de compra', roles: ['ADMINISTRADOR', 'JEFE_ALMACEN', 'COMPRADOR'] },
    { grupo: 'Compras', ruta: '/aprobacion-ordenes', texto: 'Aprobación de órdenes', roles: ['ADMINISTRADOR', 'JEFE_ALMACEN'] },
    { grupo: 'Compras', ruta: '/recepcion', texto: 'Recepción de órdenes', roles: ['ADMINISTRADOR', 'JEFE_ALMACEN', 'OPERARIO'] },
    { grupo: 'Compras', ruta: '/envios', texto: 'Envíos por correo', roles: ['ADMINISTRADOR', 'JEFE_ALMACEN', 'COMPRADOR'] },
    { grupo: 'Datos maestros', ruta: '/productos', texto: 'Productos' },
    { grupo: 'Datos maestros', ruta: '/almacenes', texto: 'Almacenes' },
    { grupo: 'Datos maestros', ruta: '/proveedores', texto: 'Proveedores' },
    { grupo: 'Reposición', ruta: '/reglas', texto: 'Reglas de reposición', roles: ['ADMINISTRADOR', 'JEFE_ALMACEN'] },
    { grupo: 'Reposición', ruta: '/alertas', texto: 'Bandeja de alertas' },
    { grupo: 'Administración', ruta: '/usuarios', texto: 'Usuarios y roles', roles: ['ADMINISTRADOR'] },
    { grupo: 'Administración', ruta: '/auditoria', texto: 'Bitácora de auditoría', roles: ['ADMINISTRADOR'] },
    { grupo: 'Administración', ruta: '/erp', texto: 'Sincronización con el ERP', roles: ['ADMINISTRADOR', 'JEFE_ALMACEN'] },
    { grupo: 'Administración', ruta: '/respaldos', texto: 'Respaldos de base de datos', roles: ['ADMINISTRADOR'] },
  ];

  visibles(grupo: string) {
    return this.opciones.filter((o) => o.grupo === grupo && (!o.roles || this.auth.tieneRol(...o.roles)));
  }
}