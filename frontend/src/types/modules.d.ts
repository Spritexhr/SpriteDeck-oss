/// <reference types="vite/client" />

declare module 'simple-mind-map' {
  const MindMap: any
  export default MindMap
}

declare module 'simple-mind-map/*' {
  const content: any
  export default content
}

declare module 'katex/contrib/mhchem' {}

