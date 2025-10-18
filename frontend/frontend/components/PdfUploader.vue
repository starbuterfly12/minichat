<script setup lang="ts">
const cfg = useRuntimeConfig()
const props = defineProps<{ collection: string }>()
const uploading = ref(false)

/* Normaliza igual que el server */
function normalizeName(s: string){
  return (s || '')
    .trim()
    .toLowerCase()
    .normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .replace(/\s+/g, '_')
    .replace(/[^a-z0-9_-]/g, '')
}

function resolveApiBase(): string {
  // 1) Intenta por .env de Nuxt
  const envBase =
    (cfg.public as any)?.apiUrl ||
    (cfg.public as any)?.API_URL ||
    (cfg.public as any)?.NUXT_PUBLIC_API_URL

  // 2) Fallback local automático
  const localBase = `http://${location.hostname}:8000`

  const base = (envBase && String(envBase).trim()) || localBase

  // Garantiza que sea absoluta con protocolo
  if (!/^https?:\/\//i.test(base)) {
    return `http://${base.replace(/^\/+/, '')}`
  }
  return base
}

async function onPick(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return

  const col = normalizeName(props.collection || '')
  if (!col) {
    alert('Escribe un nombre de colección válido antes de subir el PDF.')
    input.value = ''
    return
  }

  const apiBase = resolveApiBase()

  const fd = new FormData()
  fd.append('file', file)

  uploading.value = true
  try {
    await $fetch(`${apiBase}/upload?collection=${encodeURIComponent(col)}`, {
      method: 'POST',
      body: fd
    })
    alert('PDF subido ✅')
  } catch (err: any) {
    const msg =
      err?.data?.detail ||
      err?.data?.message ||
      err?.statusMessage ||
      err?.message ||
      'Error subiendo PDF'
    console.error('Upload error:', err)
    alert(`Error subiendo PDF 😵\n${msg}`)
  } finally {
    uploading.value = false
    input.value = ''
  }
}
</script>

<template>
  <!-- Botón visible + input superpuesto (tu patrón original) -->
  <label class="btn ghost" style="position:relative; display:inline-block; overflow:hidden;">
    <span>{{ uploading ? 'Subiendo…' : 'Subir PDF' }}</span>
    <input
      type="file"
      accept="application/pdf"
      @change="onPick"
      :disabled="uploading"
      style="position:absolute; inset:0; opacity:0; cursor:pointer;"
    />
  </label>
</template>

<style scoped>
/* Usa tus clases .btn y .ghost existentes */
</style>
