module.exports = {
  content: [
    './templates/**/*.html',          // Global Django templates
    './FMAuditor/templates/**/*.html', // App-specific templates
    './theme/static/js/**/*.js',      // Tailwind CSS used in JS files
    './theme/**/*.html',              // Include any other HTML files in the theme
  ],
  theme: {
    extend: {},
  },
  plugins: [
    require('@tailwindcss/forms'),
    require('@tailwindcss/typography'),
    require('@tailwindcss/line-clamp'),
    require('@tailwindcss/aspect-ratio'),
  ],
};

