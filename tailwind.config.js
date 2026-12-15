/** Usado por `npm run css` para gerar static/css/site.css. */
module.exports = {
  content: ['./static/*.html'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Inter"', '-apple-system', 'BlinkMacSystemFont', 'sans-serif'],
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
          paper: '#fafafa',
          surface: '#f4f4f5',
          border: '#e4e4e7',
          borderStrong: '#d4d4d8',
          muted: '#52525b',
          subtle: '#71717a',
        },
      },
    },
  },
};
