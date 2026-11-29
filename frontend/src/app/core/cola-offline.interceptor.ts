import { HttpInterceptorFn, HttpResponse } from '@angular/common/http';
import { inject } from '@angular/core';
import { catchError, of, throwError } from 'rxjs';
import { ColaOfflineService } from './cola-offline.service';

const MOVIMIENTOS = /inventario\/(ingresos|salidas)\/$/;

/** Si no hay conexión, guarda el ingreso o la salida y responde 202 («guardado para enviar después»). */
export const colaOffline: HttpInterceptorFn = (req, next) => {
  if (req.method !== 'POST' || !MOVIMIENTOS.test(req.url)) return next(req);
  if (req.headers.has('X-Sincronizando')) return next(req.clone({ headers: req.headers.delete('X-Sincronizando') }));
  const cola = inject(ColaOfflineService);
  const cuerpo = { ...(req.body as any), clave_cliente: (req.body as any)?.clave_cliente || crypto.randomUUID() };
  const guardar = () => {
    cola.guardar(req.url, cuerpo);
    return of(new HttpResponse({ status: 202, body: { sinConexion: true } }));
  };
  if (!navigator.onLine) return guardar();
  return next(req.clone({ body: cuerpo })).pipe(catchError((e) => (e.status === 0 ? guardar() : throwError(() => e))));
};
