import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ApiService, mensajeError } from '../../core/api.service';

@Component({
  selector: 'app-erp',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <h1>Sincronización con el ERP</h1>
    @if (error) { <div class="error">{{ error }}</div> }
    @if (ok) { <div class="ok">{{ ok }}</div> }

    <div class="tarjeta">
      <div class="d-flex justify-content-between align-items-center mb-3">
        <h3>Cola de Eventos</h3>
        <button class="btn btn-primary" (click)="procesar()">Procesar Ahora</button>
      </div>
      
      <table class="table">
        <thead>
          <tr>
            <th>ID</th>
            <th>Tipo</th>
            <th>Estado</th>
            <th>Intentos</th>
            <th>Último Error</th>
            <th>Fecha</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          @for (item of cola; track item.id) {
            <tr>
              <td>{{ item.id }}</td>
              <td>{{ item.tipo }}</td>
              <td>
                <span class="etiqueta" [class.verde]="item.estado === 'ENVIADO'"
                  [class.ambar]="item.estado === 'PENDIENTE'" [class.rojo]="item.estado === 'ERROR'">{{ item.estado }}</span>
              </td>
              <td>{{ item.intentos }}</td>
              <td>{{ item.ultimo_error || '-' }}</td>
              <td>{{ item.creado | date:'short' }}</td>
              <td>@if (item.estado === 'ERROR') { <button class="btn-chico" (click)="reenviar(item)">Reenviar</button> }</td>
            </tr>
          } @empty {
            <tr><td colspan="7" class="vacio">No hay eventos en la cola.</td></tr>
          }
        </tbody>
      </table>
    </div>

    <div class="tarjeta">
      <h3>Equivalencia de códigos con el ERP</h3>
      <form (ngSubmit)="agregar()" class="fila">
        <label class="chico">Tipo
          <select name="tipo" [(ngModel)]="tipo" (ngModelChange)="cargarEquivalencias()">
            <option value="producto">Producto</option><option value="almacen">Almacén</option><option value="proveedor">Proveedor</option>
          </select>
        </label>
        <label>Registro del sistema
          <select name="origen" [(ngModel)]="origen">
            <option [ngValue]="null">Seleccione...</option>
            @for (o of opciones; track o.id) { <option [ngValue]="o.id">{{ o.nombre || o.razon_social }}</option> }
          </select>
        </label>
        <label>Código en el ERP<input name="codigo" [(ngModel)]="codigo" /></label>
        <button type="submit">Agregar equivalencia</button>
      </form>
      <table style="margin-top:12px">
        <thead><tr><th>Registro</th><th>Código ERP</th><th></th></tr></thead>
        <tbody>
          @for (e of equivalencias; track e.id) {
            <tr><td>{{ e.nombre }}</td><td>{{ e.codigo_erp }}</td>
              <td><button class="btn-chico btn-peligro" (click)="quitar(e)">Quitar</button></td></tr>
          } @empty { <tr><td colspan="3" class="vacio">No hay equivalencias de este tipo.</td></tr> }
        </tbody>
      </table>
    </div>
  `
})
export class ErpComponent implements OnInit {
  private api = inject(ApiService);
  cola: any[] = [];
  error = '';
  ok = '';

  tipo: 'producto' | 'almacen' | 'proveedor' = 'producto';
  opciones: any[] = [];
  equivalencias: any[] = [];
  origen: number | null = null;
  codigo = '';
  private rutas = {
    producto: ['productos/', 'erp/equivalencias/'],
    almacen: ['almacenes/', 'erp/equivalencias-almacen/'],
    proveedor: ['proveedores/', 'erp/equivalencias-proveedor/'],
  };

  ngOnInit() {
    this.cargar();
    this.cargarEquivalencias();
  }

  cargarEquivalencias() {
    this.origen = null;
    const [origenes, eq] = this.rutas[this.tipo];
    this.api.get<any[]>(origenes).subscribe((d) => (this.opciones = d));
    this.api.get<any[]>(eq).subscribe((d) => (this.equivalencias = d));
  }

  agregar() {
    this.error = this.ok = '';
    if (!this.origen || !this.codigo.trim()) { this.error = 'Elija el registro y escriba el código del ERP.'; return; }
    this.api.post(this.rutas[this.tipo][1], { [this.tipo]: this.origen, codigo_erp: this.codigo.trim() }).subscribe({
      next: () => { this.ok = 'Equivalencia registrada.'; this.codigo = ''; this.cargarEquivalencias(); },
      error: (e) => (this.error = mensajeError(e)),
    });
  }

  quitar(e: any) {
    this.api.delete(`${this.rutas[this.tipo][1]}${e.id}/`).subscribe({
      next: () => this.cargarEquivalencias(),
      error: (err) => (this.error = mensajeError(err)),
    });
  }

  reenviar(item: any) {
    this.error = this.ok = '';
    this.api.post<any>(`erp/cola/${item.id}/reenviar/`).subscribe({
      next: (r) => { this.ok = `Documento reenviado: ${r.estado}.`; this.cargar(); },
      error: (e) => (this.error = mensajeError(e)),
    });
  }

  cargar() {
    this.api.get<any[]>('erp/cola/').subscribe({
      next: (data) => this.cola = data,
      error: (e) => this.error = mensajeError(e)
    });
  }

  procesar() {
    this.error = this.ok = '';
    this.api.post('erp/cola/procesar/').subscribe({
      next: () => {
        this.ok = 'Cola procesada correctamente.';
        this.cargar(); // Recargamos la tabla para ver los cambios
      },
      error: (e) => this.error = mensajeError(e)
    });
  }
}