/** Usado por `npm run css` para gerar static/css/site.css. */
module.exports = {
  content: ['./static/*.html'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Archivo"', '-apple-system', 'BlinkMacSystemFont', 'sans-serif'],
        mono: ['"IBM Plex Mono"', 'monospace'],
      },
      colors: {
        lab: {
          green: '#38761d',
          greenDark: '#2b5c16',
          greenLight: '#eef5eb',
          greenBorder: '#c5d9bd',
          black: '#000000',
          white: '#ffffff',
          paper: '#f3f7f5',
          tinta: '#0b2a2c',
          tapajos: '#0f6f78',
          ocre: '#ecc27f',
          ceu: '#e4f0ee',
          surface: '#f4f4f5',
          border: '#e4e4e7',
          borderStrong: '#c9d6d3',
          muted: '#52525b',
          subtle: '#71717a',
        },
      },
    },
  },
};
