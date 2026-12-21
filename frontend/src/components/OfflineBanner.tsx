import { useEffect, useState } from "react";
import { discard, flushQueue, retry, useOnline, useQueue, useQueueSync } from "../offlineQueue";
import { useFormat } from "../format";
import Dialog from "./Dialog";
import { useToast } from "./toast";

/** Avisa cuando no hay red y muestra lo que quedó pendiente de enviar. */
export default function OfflineBanner() {
  const fmt = useFormat();
  const notify = useToast();
  const online = useOnline();
  const queue = useQueue();
  const [open, setOpen] = useState(false);

  useQueueSync(({ sent, failed }) => {
    if (sent) notify({ text: `Se enviaron ${sent} movimiento(s) guardados sin conexión.` });
    if (failed) notify({ type: "warning", text: `${failed} movimiento(s) no se pudieron guardar. Revisalos en «Pendientes».` });
  });

  // Sin nada pendiente el aviso desaparece: el diálogo no puede quedar «abierto» para la próxima vez.
  useEffect(() => {
    if (queue.length === 0) setOpen(false);
  }, [queue.length]);

  if (online && queue.length === 0) return null;
  const rejected = queue.filter((entry) => entry.error).length;

  return (
    <>
      <div className={`banner ${online ? "pending" : "offline"}`} role="status">
        <span>
          {online
            ? `${queue.length} movimiento(s) pendientes de enviar${rejected ? ` (${rejected} con error)` : ""}.`
            : `Sin conexión. Podés seguir cargando gastos e ingresos: se guardan en este dispositivo${
                queue.length ? ` (${queue.length} pendiente(s))` : ""
              } y se envían al volver la red.`}
        </span>
        {queue.length > 0 && (
          <>
            {online && (
              <button type="button" className="ghost" onClick={() => flushQueue()}>Enviar ahora</button>
            )}
            <button type="button" className="ghost" onClick={() => setOpen(true)}>Pendientes</button>
          </>
        )}
      </div>
      {open && (
        <Dialog title="Pendientes de enviar" onClose={() => setOpen(false)} wide>
          {queue.length === 0 ? (
            <p className="muted">No queda nada pendiente.</p>
          ) : (
            <div className="dialog-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Tipo</th>
                    <th>Fecha</th>
                    <th>Descripción</th>
                    <th className="num">Monto</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {queue.map((entry) => (
                    <tr key={entry.id}>
                      <td>{entry.kind === "expense" ? "Gasto" : "Ingreso"}</td>
                      <td>{fmt.date(entry.payload.date)}</td>
                      <td>
                        {entry.payload.description}
                        {entry.error && <div className="negative small">No se guardó: {entry.error}</div>}
                      </td>
                      <td className="num">{fmt.moneyIn(entry.payload.amount, entry.payload.currency)}</td>
                      <td className="row-actions">
                        {entry.error && (
                          <button type="button" className="ghost" onClick={() => retry(entry.id)}>Reintentar</button>
                        )}
                        <button type="button" className="ghost danger" onClick={() => discard(entry.id)}>Descartar</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <div className="dialog-actions">
            <button type="button" className="ghost" onClick={() => setOpen(false)}>Cerrar</button>
          </div>
        </Dialog>
      )}
    </>
  );
}
