const fs=require('fs'); for(const name of ['react','react-dom']) {fs.copyFileSync(`node_modules/${name}/umd/${name}.production.min.js`,`vendor/${name}.production.min.js`);}
