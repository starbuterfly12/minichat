<script setup lang="ts">
import PdfUploader from '~/components/PdfUploader.vue'

const cfg = useRuntimeConfig()

/* ---------- utils ---------- */
function normalizeName(s: string){
  return (s || '')
    .trim()
    .toLowerCase()
    .normalize('NFD').replace(/[\u0300-\u036f]/g, '') // quita tildes
    .replace(/\s+/g, '_')                             // espacios -> _
    .replace(/[^a-z0-9_-]/g, '');                     // deja solo a-z 0-9 _ -
}

/* ---------- estado ---------- */
const collection = ref('mi_libro')
const question   = ref('')
const log        = ref<string[]>([])        // SOLO chat (preguntas/respuestas)
const statusLog  = ref<string[]>([])        // SOLO estado WS (panel derecho)
let   ws: WebSocket | null = null
const wsUp = ref(false)
const streaming = ref(false)

const normalizedCollection = computed(() =>
  collection.value ? normalizeName(collection.value) : ''
)

const lastStatus = computed(() => statusLog.value.slice(-2))

function validCollection(name?: string){
  return !!name && /^[\w-]+$/.test(name.trim())
}

/* ---------- WS ---------- */
function connectWS (){
  const raw = (collection.value || '')
  if (!validCollection(raw)) {
    statusLog.value.push('⚠️ Nombre de colección inválido')
    wsUp.value = false
    return
  }
  const col = normalizeName(raw)

  if (ws && (ws.readyState === 0 || ws.readyState === 1)) {
    try { ws.close() } catch {}
  }

  const wsBase = (cfg.public && (cfg.public as any).wsUrl) || 'ws://localhost:8000'
  ws = new WebSocket(`${wsBase}/ws/chat/${encodeURIComponent(col)}`)

  ws.onopen   = () => { wsUp.value = true;  statusLog.value.push(`✅ Conectado al WS (RAG) [${col}]`) }
  ws.onclose  = () => { wsUp.value = false; statusLog.value.push('🔌 Conexión cerrada') }
  ws.onerror  = (e) => { wsUp.value = false; console.error('WS error', e); statusLog.value.push('❌ Error en WS (ver consola)') }

  ws.onmessage = (e) => {
    try {
      const msg = JSON.parse(e.data as string)

      // Estado (solo panel derecho)
      if (msg.type === 'status') { statusLog.value.push(`ℹ️ ${msg.text}`); return }
      if (msg.type === 'error')  { statusLog.value.push(`❌ ${msg.text}`);  return }

      // Chat (abajo)
      if (msg.type === 'chunk') {
        if (!streaming.value) {
          log.value.push(msg.text || '')
          streaming.value = true
        } else {
          const i = log.value.length - 1
          if (i >= 0) log.value[i] = (log.value[i] || '') + (msg.text || '')
        }
        return
      }

      if (msg.type === 'done') {
        streaming.value = false
        const i = log.value.length - 1
        if (i >= 0) log.value[i] = (log.value[i] || '') + '  💬'
        return
      }

      if (msg.type === 'answer') {
        streaming.value = false
        log.value.push((msg.text || '') + '  💬')
        return
      }

      log.value.push(String(e.data))
    } catch {
      log.value.push(String(e.data))
    }
  }
}

onMounted(() => { if (validCollection(collection.value)) connectWS() })
onBeforeUnmount(() => { try { ws?.close() } catch {} })

function reconnect(){ connectWS() }

function ask(){
  const q = question.value.trim()
  if (!q) return
  if (!ws || ws.readyState !== 1) {
    statusLog.value.push('⚠️ WS no conectado. Usa “Reconectar WS”.')
    return
  }
  // pinta la pregunta
  log.value.push(`🙋 ${q}`)
  streaming.value = false
  try {
    ws.send(JSON.stringify({ question: q, k: 4 }))
  } catch (err) {
    console.error('WS send error', err)
    statusLog.value.push('❌ No se pudo enviar la pregunta')
  } finally {
    question.value = ''
  }
}

/* ---------- limpiar chat ---------- */
function clearChat(){
  streaming.value = false
  log.value = []
}
</script>

<template>
  <main class="container">
    <!-- Título centrado -->
    <h1 class="h1">Minichat</h1>
    <p class="sub">Sube un PDF, coloca un nombre para guardarlo y pregunta</p>

    <!-- Panel superior -->
    <section class="row" style="margin-top:18px;">
      <!-- Izquierda: controles -->
      <div class="col">
        <div class="stack">
          <div>
            <label style="font-weight:700; display:block; margin-bottom:6px;">Nombre de colección</label>
            <input v-model="collection" class="input" placeholder="mi_libro" />
          </div>

          <!-- Subir PDF (botón del componente) -->
          <div>
            <PdfUploader :collection="normalizedCollection" />
          </div>

          <!-- Reconectar -->
          <div>
            <button class="btn ghost" @click="reconnect">Reconectar WS</button>
          </div>
        </div>
      </div>

      <!-- Derecha: estado -->
      <div class="col">
        <div class="card status">
          <div class="badge">
            <span class="dot" :class="wsUp ? 'ok' : 'off'"></span>
            <strong>Estado WS:</strong>
            <span>{{ wsUp ? 'Conectado' : 'Desconectado' }}</span>
          </div>
          <div style="color:var(--muted); font-size:13px;">
            <div v-for="(line, i) in lastStatus" :key="i">{{ line }}</div>
          </div>
        </div>
      </div>
    </section>

    <!-- Pregunta -->
    <section style="margin-top:22px;">
      <div class="askRow">
        <input
          v-model="question"
          class="input"
          placeholder="Escribe tu pregunta y presiona Enter…"
          @keyup.enter="ask"
        />
        <button class="btn" @click="ask">Preguntar</button>
      </div>
    </section>

    <!-- Log (solo chat) + limpiar -->
    <section style="margin-top:18px;">
      <div class="card">
        <pre class="log">{{ log.join('\n\n') }}</pre>
        <div class="helpbar">
          <span>💡 Respuestas solo basadas en tu PDF. Si no está, verás el aviso requerido.</span>
          <div style="display:flex; gap:8px; align-items:center;">
            <button class="btn ghost" style="padding:.45rem .75rem;" @click="clearChat">
              Limpiar chat
            </button>
            <span style="opacity:.8">💙 RAG + Sockets + Nuxt</span>
          </div>
        </div>
      </div>
    </section>
  </main>
</template>

<style scoped>
/* usa estilos globales definidos en app.vue */
</style>
