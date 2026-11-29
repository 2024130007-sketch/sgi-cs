import { Component, OnInit, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { HttpClient } from '@angular/common/http';
import { ApiService } from '../../core/api.service';
import { API_URL } from '../../core/config';

/** Pantalla de reportes (#31): descarga de stock, kardex y órdenes en PDF o Excel. */
@Component({
  selector: 'app-reportes',
  imports: [FormsModule],
  template: `
    <h1>Reportes</h1>
    @if (error) { <div class="error">{{ error }}</div> }
    @if (ok) { <div class="ok">{{ ok }}</div> }

    <div class="tarjeta">
      <h3>Stock actual</h3>
      <p>Disponible por producto, lote y almacén.</p>
      <button (click)="descargar('stock', 'pdf')">PDF</button>
      <button class="btn-sec" (click)="descargar('stock', 'xlsx')">Excel</button>
    </div>

    <div class="tarjeta">
      <h3>Kardex</h3>
      <p>Últimos 200 movimientos.</p>
      <label>Almacén
        <select name="almacen" [(ngModel)]="almacen">
          <option [ngValue]="null">Todos</option>
          @for (a of almacenes; track a.id) { <option [ngValue]="a.id">{{ a.nombre }}</option> }
        </select>
      </label>
      <button (click)="descargar('kardex', 'pdf', { almacen })">PDF</button>
      <button class="btn-sec" (click)="descargar('kardex', 'xlsx', { almacen })">Excel</button>
    </div>

    <div class="tarjeta">
      <h3>Órdenes de compra</h3>
      <p>Todas las órdenes, o filtradas por estado.</p>
      <label>Estado<input name="estado" [(ngModel)]="estado" placeholder="Opcional" /></label>
      <button (click)="descargar('ordenes', 'pdf', { estado })">PDF</button>
      <button class="btn-sec" (click)="descargar('ordenes', 'xlsx', { estado })">Excel</button>
    </div>

    <div class="tarjeta">
      <h3>Reportes de gestión</h3>
      <div class="fila">
        <label class="chico">Días<input type="number" min="1" name="dias" [(ngModel)]="dias" /></label>
        <label>Kardex de un producto
          <select name="producto" [(ngModel)]="producto">
            <option [ngValue]="null">Todos</option>
            @for (p of productos; track p.id) { <option [ngValue]="p.id">{{ p.sku }} - {{ p.nombre }}</option> }
          </select>
        </label>
        <button (click)="descargar('kardex', 'pdf', { producto })">Kardex PDF</button>
        <button class="btn-sec" (click)="descargar('kardex', 'xlsx', { producto })">Kardex Excel</button>
      </div>
      <table style="margin-top:12px">
        <tbody>
          @for (r of gestion; track r.ruta) {
            <tr><td>{{ r.nombre }}</td>
              <td><button class="btn-chico" (click)="descargar(r.ruta, 'pdf', { dias })">PDF</button>
                <button class="btn-chico btn-sec" (click)="descargar(r.ruta, 'xlsx', { dias })">Excel</button></td></tr>
          }
        </tbody>
      </table>
    </div>
  `,
})
export class ReportesComponent implements OnInit {
  private http = inject(HttpClient);
  private api = inject(ApiService);
  private base = API_URL; // cámbiala por la URL base que use api.service.ts
  almacenes: any[] = [];
  almacen: number | null = null;
  estado = '';
  dias = 90;
  producto: number | null = null;
  productos: any[] = [];
  gestion = [
    { ruta: 'valorizado', nombre: 'Stock valorizado' },
    { ruta: 'vencimientos', nombre: 'Productos próximos a vencer (según los días)' },
    { ruta: 'mermas', nombre: 'Mermas' },
    { ruta: 'rotacion', nombre: 'Rotación de inventario (según los días)' },
    { ruta: 'proveedores', nombre: 'Cumplimiento de proveedores' },
    { ruta: 'pendientes', nombre: 'Órdenes de compra pendientes' },
  ];
  error = '';
  ok = '';

  ngOnInit() {
    this.api.get<any[]>('almacenes/').subscribe((d) => (this.almacenes = d));
    this.api.get<any[]>('productos/').subscribe((d) => (this.productos = d));
  }

  descargar(reporte: string, formato: 'pdf' | 'xlsx', filtros: Record<string, any> = {}) {
    this.error = this.ok = '';
    const params: Record<string, string> = { formato };
    for (const [k, v] of Object.entries(filtros)) if (v !== null && v !== undefined && v !== '') params[k] = String(v);

    this.http.get(`${this.base}/reportes/${reporte}/`, { params, responseType: 'blob' }).subscribe({
      next: (blob) => {
        const url = URL.createObjectURL(blob);
        const enlace = document.createElement('a');
        enlace.href = url;
        enlace.download = `${reporte}.${formato}`;
        enlace.click();
        URL.revokeObjectURL(url);
        this.ok = `Reporte de ${reporte} descargado en ${formato.toUpperCase()}.`;
      },
      error: () => (this.error = 'No se pudo descargar el reporte. Verifique su sesión y que el servidor esté activo.'),
    });
  }
}