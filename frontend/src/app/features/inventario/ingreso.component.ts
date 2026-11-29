import { Component, OnInit, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService, mensajeError } from '../../core/api.service';
import { EscanerComponent, ResultadoEscaneo } from './escaner.component';

/** Vista RegistroIngreso (CU-04, RF-14/15/31). Incluye lectura de código de barras en modo teclado (CU-17). */
@Component({
  selector: 'app-ingreso',
  imports: [FormsModule, EscanerComponent],
  template: `
    <h1>Registrar ingreso de mercadería</h1>
    @if (error) { <div class="error">{{ error }}</div> }
    @if (ok) { <div class="ok">{{ ok }}</div> }

    <div class="tarjeta">
      <app-escaner (escaneado)="usarEscaneo($event)" />
    </div>

    <div class="tarjeta">
      <form (ngSubmit)="registrar()">
        <div class="fila">
          <label>Almacén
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
        </div>
        <div class="fila" style="margin-top:10px">
          <label class="chico">Cantidad<input name="cantidad" type="number" min="1" [(ngModel)]="form.cantidad" /></label>
          <label>N.º de lote<input name="lote" [(ngModel)]="form.numero_lote" /></label>
          <label>Fecha de fabricación<input name="fab" type="date" [(ngModel)]="form.fecha_fabricacion" /></label>
          <label>Fecha de vencimiento<input name="venc" type="date" [(ngModel)]="form.fecha_vencimiento" /></label>
          <label>Proveedor
            <select name="proveedor" [(ngModel)]="form.proveedor">
              <option [ngValue]="null">(sin proveedor)</option>
              @for (p of proveedores; track p.id) { <option [ngValue]="p.id">{{ p.razon_social }}</option> }
            </select>
          </label>
          <label>Documento (guía/factura)<input name="doc" [(ngModel)]="form.documento" /></label>
          <button type="submit">Registrar ingreso</button>
        </div>
      </form>
    </div>
  `,
})
export class IngresoComponent implements OnInit {
  private api = inject(ApiService);
  almacenes: any[] = [];
  productos: any[] = [];
  proveedores: any[] = [];
  form: any = this.vacio();
  error = '';
  ok = '';

  vacio() { return { almacen: null, producto: null, cantidad: 1, numero_lote: '', fecha_vencimiento: '', fecha_fabricacion: '', proveedor: null, documento: '' }; }

  ngOnInit() {
    this.api.get<any[]>('almacenes/').subscribe((d) => (this.almacenes = d.filter((a) => a.activo)));
    this.api.get<any[]>('productos/').subscribe((d) => (this.productos = d.filter((p) => p.activo)));
    this.api.get<any[]>('proveedores/').subscribe((d) => (this.proveedores = d.filter((p) => p.activo)));
  }

  /** Rellena el formulario con lo leído; no borra lo que el código no trae. */
  usarEscaneo(r: ResultadoEscaneo) {
    this.error = this.ok = '';
    this.form.producto = r.producto.id;
    if (r.lote) this.form.numero_lote = r.lote;
    if (r.vencimiento) this.form.fecha_vencimiento = r.vencimiento;
  }

  registrar() {
    this.error = this.ok = '';
    const f = this.form;
    if (!f.almacen || !f.producto) { this.error = 'Seleccione el almacén y el producto.'; return; }
    if (!f.cantidad || f.cantidad <= 0) { this.error = 'La cantidad debe ser mayor a cero.'; return; }
    const cuerpo = { ...f, fecha_vencimiento: f.fecha_vencimiento || null, fecha_fabricacion: f.fecha_fabricacion || null };
    this.api.post('inventario/ingresos/', cuerpo).subscribe({
      next: (r: any) => {
        this.ok = r?.sinConexion
          ? 'Sin conexión: el ingreso quedó guardado y se enviará al recuperar la red.'
          : 'Ingreso registrado correctamente. El stock fue actualizado.';
        this.form = { ...this.vacio(), almacen: f.almacen };
      },
      error: (e) => (this.error = mensajeError(e)),
    });
  }
}
