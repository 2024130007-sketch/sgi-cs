import { Component, OnInit, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService, mensajeError } from '../../core/api.service';
import { EscanerComponent, ResultadoEscaneo } from './escaner.component';

/** Vista RegistroSalida (CU-05, RF-16/17/19): descuenta lotes por FEFO. */
@Component({
  selector: 'app-salida',
  imports: [FormsModule, EscanerComponent],
  template: `
    <h1>Registrar salida de mercadería (FEFO)</h1>
    @if (error) { <div class="error">{{ error }}</div> }

    @if (aviso) { <div class="ok">{{ aviso }}</div> }

    <div class="tarjeta">
      <app-escaner (escaneado)="usarEscaneo($event)" />
    </div>

    <div class="tarjeta">
      <form (ngSubmit)="registrar()" class="fila">
        <label>Almacén de origen
          <select name="almacen" [(ngModel)]="form.almacen">
            <option [ngValue]="null">Seleccione...</option>
            @for (a of almacenes; track a.id) { <option [ngValue]="a.id">{{ a.nombre }}</option> }
          </select>
        </label>
        <label>Producto
          <select name="producto" [(ngModel)]="form.producto">
            <option [ngValue]="null">Seleccione...</option>
            @for (p of productos; track p.id) { <option [ngValue]="p.id">{{ p.sku }} - {{ p.nombre }}</option> }
          </select>
        </label>
        <label class="chico">Cantidad<input name="cantidad" type="number" min="1" [(ngModel)]="form.cantidad" /></label>
        <label>Documento (pedido/guía)<input name="doc" [(ngModel)]="form.documento" /></label>
        <button type="submit">Registrar salida</button>
        <button type="button" class="btn-sec" (click)="reservar()">Reservar para preparar</button>
      </form>
    </div>

    @if (reservas.length) {
      <h3>Salidas en preparación (stock reservado)</h3>
      <table style="margin-bottom:16px">
        <thead><tr><th>#</th><th>Almacén</th><th>Detalle</th><th>Documento</th><th></th></tr></thead>
        <tbody>
          @for (r of reservas; track r.id) {
            <tr><td>{{ r.id }}</td><td>{{ r.almacen_nombre }}</td>
              <td>@for (d of r.detalles; track $index) { <div>{{ d.cantidad }} × {{ d.producto }} (lote {{ d.lote_numero }})</div> }</td>
              <td>{{ r.documento }}</td>
              <td><button class="btn-chico" (click)="resolver(r, 'confirmar')">Confirmar salida</button>
                <button class="btn-chico btn-peligro" (click)="resolver(r, 'cancelar')">Cancelar reserva</button></td></tr>
          }
        </tbody>
      </table>
    }

    @if (resultado) {
      <div class="ok">Salida registrada. Lotes asignados por FEFO (primero en vencer, primero en salir):</div>
      <table>
        <thead><tr><th>Producto</th><th>Lote</th><th>Vence</th><th>Cantidad</th></tr></thead>
        <tbody>
          @for (d of resultado.detalles; track $index) {
            <tr><td>{{ d.producto }}</td><td>{{ d.lote_numero }}</td><td>{{ d.vencimiento || '—' }}</td><td>{{ d.cantidad }}</td></tr>
          }
        </tbody>
      </table>
    }
  `,
})
export class SalidaComponent implements OnInit {
  private api = inject(ApiService);
  almacenes: any[] = [];
  productos: any[] = [];
  form: any = { almacen: null, producto: null, cantidad: 1, documento: '' };
  resultado: any = null;
  error = '';
  aviso = '';

  /** Selecciona el producto leído. El lote de salida lo sigue asignando FEFO. */
  usarEscaneo(r: ResultadoEscaneo) {
    this.error = '';
    this.form.producto = r.producto.id;
    this.aviso = r.lote
      ? `Producto seleccionado. Lote leído: ${r.lote}; el sistema asignará los lotes por FEFO.`
      : 'Producto seleccionado.';
  }

  ngOnInit() {
    this.api.get<any[]>('almacenes/').subscribe((d) => (this.almacenes = d.filter((a) => a.activo)));
    this.api.get<any[]>('productos/').subscribe((d) => (this.productos = d.filter((p) => p.activo)));
    this.cargarReservas();
  }

  reservas: any[] = [];

  cargarReservas() {
    this.api.get<any[]>('inventario/reservas/').subscribe({ next: (d) => (this.reservas = d), error: () => {} });
  }

  reservar() {
    this.error = this.aviso = '';
    this.resultado = null;
    const f = this.form;
    if (!f.almacen || !f.producto) { this.error = 'Seleccione el almacén y el producto.'; return; }
    if (!f.cantidad || f.cantidad <= 0) { this.error = 'La cantidad debe ser mayor a cero.'; return; }
    this.api.post('inventario/reservas/', f).subscribe({
      next: () => { this.aviso = 'Stock reservado. Confirme la salida cuando esté preparada.'; this.cargarReservas(); },
      error: (e) => (this.error = mensajeError(e)),
    });
  }

  resolver(r: any, accion: 'confirmar' | 'cancelar') {
    this.error = this.aviso = '';
    this.api.post<any>(`inventario/reservas/${r.id}/${accion}/`).subscribe({
      next: (resp) => {
        if (accion === 'confirmar') this.resultado = resp;
        else this.aviso = 'Reserva cancelada: el stock quedó disponible.';
        this.cargarReservas();
      },
      error: (e) => (this.error = mensajeError(e)),
    });
  }

  registrar() {
    this.error = '';
    this.resultado = null;
    this.aviso = '';
    const f = this.form;
    if (!f.almacen || !f.producto) { this.error = 'Seleccione el almacén y el producto.'; return; }
    if (!f.cantidad || f.cantidad <= 0) { this.error = 'La cantidad debe ser mayor a cero.'; return; }
    this.api.post<any>('inventario/salidas/', f).subscribe({
      next: (r) => {
        if (r?.sinConexion) this.aviso = 'Sin conexión: la salida quedó guardada y se enviará al recuperar la red.';
        else this.resultado = r;
      },
      error: (e) => (this.error = mensajeError(e)),
    });
  }
}
