/* An explicitly operated local training receiver. No device or provider calls. */
(() => {
  "use strict";
  const desk = document.querySelector("#station-desk");
  const state = desk.querySelector("output");
  const note = desk.querySelector("input[type=text]");
  const proposal = desk.querySelector("#station-proposal");
  const send = desk.querySelector("#station-send");
  const lookup = desk.querySelector("#station-look");
  const ack = desk.querySelector("#station-ack");
  let operation, release, busy = false;
  const key = "radik.station.training.active.v01";
  try { operation = JSON.parse(localStorage.getItem(key)); } catch (_) {}
  function database() {
    return new Promise((resolve,reject) => {
      const request = indexedDB.open("radik-station-training-v1", 1);
      request.onupgradeneeded = () => request.result.createObjectStore("inbox", {keyPath:"id"});
      request.onsuccess = () => resolve(request.result);
      request.onerror = request.onblocked = () => reject(new Error("receiver_unavailable"));
    });
  }
  async function receive(action) {
    const db = await database();
    try {
      return await new Promise((resolve,reject) => {
        const tx = db.transaction("inbox", action === "read" ? "readonly" : "readwrite");
        const inbox = tx.objectStore("inbox");
        let body;
        const read = inbox.get(operation.id);
        read.onsuccess = () => {
          body = read.result;
          if (action === "send" && !body) {
            body = {...operation.message, received_at:new Date().toISOString(), acknowledged_at:null};
            inbox.add(body);
          } else if (action === "ack" && body && !body.acknowledged_at) {
            body = {...body, acknowledged_at:new Date().toISOString()};
            inbox.put(body);
          }
        };
        tx.oncomplete = () => resolve(body);
        tx.onabort = tx.onerror = () => reject(new Error("receiver_unconfirmed"));
      });
    } finally { db.close(); }
  }
  function persist(status, message) {
    operation.status = status;
    localStorage.setItem(key, JSON.stringify(operation));
    state.textContent = message + " · " + operation.id;
    display();
  }
  function display() {
    if (operation && !state.textContent) state.textContent = operation.status + " · " + operation.id;
    proposal.disabled = busy || operation && ["AUTHORIZED","DELIVERY_UNKNOWN"].includes(operation.status);
    send.disabled = busy || operation?.status !== "PROPOSED";
    lookup.disabled = busy || !operation || operation.status === "PROPOSED";
    ack.disabled = busy || operation?.status !== "READBACK";
  }
  document.querySelector("#station").addEventListener("radik-station-focus", event => {
    release = event.detail;
  });
  proposal.addEventListener("click", () => {
    if (!release || !note.value.trim()) {
      state.textContent = "Attach the observation window and enter a note.";
      return;
    }
    const id = crypto.randomUUID();
    operation = {id, message:{id, shift:release.shift, tick:release.tick,
      window_name:release.name, note:note.value.trim().slice(0,240)}};
    persist("PROPOSED", "Review the note, then authorize its delivery to the training inbox");
  });
  async function operator(action) {
    if (busy || !operation) return;
    busy = true;
    display();
    try {
      if (action === "send") {
        persist("AUTHORIZED", "Operator authorized one local delivery");
        await receive("send");
        persist("DELIVERY_UNKNOWN", "Receiver response deliberately withheld. Check the same receipt to reconcile");
      } else {
        if (action === "ack") await receive("ack");
        const record = await receive("read");
        if (!record || ["id","shift","tick","window_name","note"].some(name => record[name] !== operation.message[name])) {
          persist("DELIVERY_UNKNOWN", "No matching receiver readback. Delivery remains unknown");
          return;
        }
        persist(record.acknowledged_at ? "ACKNOWLEDGED" : "READBACK",
          record.acknowledged_at ? "Visitor acknowledgement read back" : "Delivery verified in the receiver");
      }
    } catch (_) {
      try { persist("DELIVERY_UNKNOWN", "The receiver could not be verified"); }
      catch (_) { state.textContent = "The local receipt status could not be preserved. Do not resend."; }
    } finally { busy = false; display(); }
  }
  send.addEventListener("click", () => operator("send"));
  lookup.addEventListener("click", () => operator("read"));
  ack.addEventListener("click", () => operator("ack"));
  display();
})();
