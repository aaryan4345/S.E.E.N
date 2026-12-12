// Tailwind for the Webpack production build (`next build --webpack`). Turbopack (dev) uses the
// `@tailwindcss/turbopack` loader configured in next.config.ts.
const config = {
  plugins: { "@tailwindcss/postcss": {} },
};

export default config;
