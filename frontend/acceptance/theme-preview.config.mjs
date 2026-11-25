import {defineConfig} from 'vite'
import react from '@vitejs/plugin-react'
export default defineConfig({plugins:[react()],base:'/theme-preview/',build:{outDir:'dist/theme-preview',emptyOutDir:true,rollupOptions:{input:'acceptance/theme-preview.html'}}})
