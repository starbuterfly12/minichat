<template>
  <NuxtPage />
</template>

<style>
:root{
  /* paleta navy + blanco */
  --bg: #ffffff;
  --text: #0b1220;
  --muted: #5b667a;
  --primary: #0b3d91;   /* navy */
  --primary-700: #092f71;
  --border: #e7ebf0;
  --card: #f6f8fb;
  --radius: 14px;
}

html, body, #__nuxt { height: 100%; }
body{
  margin:0;
  background: var(--bg);
  color: var(--text);
  font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, Inter, "Helvetica Neue", Arial;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}

.container{
  max-width: 980px;
  margin: 36px auto 56px;
  padding: 0 20px;
}

.h1{
  text-align: center;
  font-size: clamp(34px, 4.2vw, 56px);
  font-weight: 800;
  letter-spacing: -.02em;
  margin: 6px 0 4px;
}

.sub{
  text-align: center;
  color: var(--muted);
  margin: 0 0 24px;
}

.row{ display:flex; gap:18px; align-items:flex-start; flex-wrap:wrap; }
.col{ flex:1 1 420px; }

.stack{ display:flex; flex-direction:column; gap:12px; }

.input{
  padding:.7rem .9rem;
  border:1px solid var(--border);
  border-radius: var(--radius);
  background: #fff;
  color: var(--text);
  outline:none;
  transition: box-shadow .15s ease, border-color .15s ease;
}
.input:focus{
  border-color: color-mix(in srgb, var(--primary) 60%, #fff);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--primary) 20%, transparent);
}

.btn{
  padding:.72rem 1rem;
  border:1px solid var(--border);
  border-radius: var(--radius);
  background: var(--primary);
  color:#fff;
  font-weight: 600;
  cursor:pointer;
  transition: transform .06s ease, background .15s ease, box-shadow .15s ease;
}
.btn:hover{ transform: translateY(-1px); background: var(--primary-700); }
.btn.ghost{
  background: #fff;
  color: var(--text);
  border-color: var(--border);
}
.btn.ghost:hover{
  border-color: color-mix(in srgb, var(--primary) 60%, #fff);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--primary) 18%, transparent);
}

.card{
  background: var(--card);
  border:1px solid var(--border);
  border-radius: var(--radius);
}

.status{
  padding: 12px 14px;
  display:flex; flex-direction:column; gap:8px;
}
.badge{
  display:inline-flex; align-items:center; gap:8px;
  font-size: 14px;
}
.dot{
  width:10px;height:10px;border-radius:999px; display:inline-block;
  background:#bbb;
}
.dot.ok{ background:#16a34a; }  /* verde */
.dot.off{ background:#ef4444; } /* rojo */

.askRow{ display:flex; gap:12px; align-items:center; }
.askRow .input{ flex:1; }

.log{
  white-space: pre-wrap;
  padding: 16px 18px;
  min-height: 320px;
  line-height: 1.45;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace;
  border-top-left-radius: var(--radius);
  border-top-right-radius: var(--radius);
}

.helpbar{
  display:flex; align-items:center; justify-content:space-between;
  gap:10px; padding: 10px 14px; border-top:1px solid var(--border);
  border-bottom-left-radius: var(--radius);
  border-bottom-right-radius: var(--radius);
  color: var(--muted);
  font-size: 13px;
}

.uploader-btn{ cursor:pointer; } /* para el label del uploader */
</style>
