// Record the exact successful compiler output, not a minifier-dependent banner.
const fs = require('fs');
const crypto = require('crypto');
const hash = path => crypto.createHash('sha256').update(fs.readFileSync(path)).digest('hex');
const files = ['src/tailwind.css', 'src/tailwind.input.css', 'src/app.js', 'tailwind.config.js', 'vendor/react.production.min.js', 'vendor/react-dom.production.min.js'];
const info = { tailwind: require('tailwindcss/package.json').version, react: require('react/package.json').version, files: Object.fromEntries(files.map(path => [path, hash(path)])) };
fs.writeFileSync('build-info.json', JSON.stringify(info, null, 2) + '\n');
