import * as cheerio from 'cheerio';
import fs from 'fs/promises';
import path from 'path';
import { fileURLToPath } from 'url';
import axios from 'axios';
import https from 'https';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const RAW_DIR = path.join(__dirname, '../src/data/raw');
const RAW_TMP_DIR = path.join(__dirname, '../src/data/raw_tmp');
const MAX_PAGES = 50;

const agent = new https.Agent({
    rejectUnauthorized: false,
    // Lower security level to accept small keys
    ciphers: 'DEFAULT@SECLEVEL=0'
});

const SECTIONS = [
    { name: 'vendita', url: 'https://www.royalteam-immobiliare.it/it/immobili-in-vendita' },
    { name: 'affitto', url: 'https://www.royalteam-immobiliare.it/it/immobili-in-affitto' }
];

async function downloadPage(url, filepath) {
    try {
        console.log(`Downloading ${url}...`);
        const response = await axios.get(url, {
            httpsAgent: agent,
            responseType: 'text',
            timeout: 20000,
            // Mimic a browser just in case
            headers: {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            }
        });

        const html = response.data;
        const $ = cheerio.load(html);
        const boxCount = $('.box-annuncio').length;

        if (html.includes('Nessun immobile trovato') || boxCount === 0) {
            console.log(`No listings on page (boxes: ${boxCount}). Stopping section.`);
            return false;
        }

        await fs.writeFile(filepath, html);
        console.log(`Saved ${path.basename(filepath)} (${boxCount} listings).`);
        return true;
    } catch (error) {
        if (error.response && error.response.status === 404) {
            console.log('404 Not Found.');
            return false;
        }
        console.error(`Error downloading ${url}:`, error.message);
        throw error;
    }
}

async function run() {
    await fs.rm(RAW_TMP_DIR, { recursive: true, force: true });
    await fs.mkdir(RAW_TMP_DIR, { recursive: true });

    try {
        for (const section of SECTIONS) {
            console.log(`--- Fetching ${section.name} listings ---`);
            let sectionPage = 1;
            let downloadedPages = 0;

            while (sectionPage <= MAX_PAGES) {
                const url = `${section.url}?page=${sectionPage}`;
                const filename = `${section.name}_page_${sectionPage}.html`;
                const filepath = path.join(RAW_TMP_DIR, filename);

                const hasListings = await downloadPage(url, filepath);
                if (!hasListings) break;

                downloadedPages++;
                sectionPage++;
                await new Promise(r => setTimeout(r, 1000));
            }

            if (downloadedPages === 0) {
                throw new Error(`No pages downloaded for section "${section.name}". Aborting to preserve existing listings.`);
            }
        }

        // Replace RAW_DIR contents atomically so stale HTML pages can never resurrect deleted listings
        await fs.mkdir(RAW_DIR, { recursive: true });
        const existingFiles = await fs.readdir(RAW_DIR);
        for (const file of existingFiles) {
            if (file.endsWith('.html')) {
                await fs.unlink(path.join(RAW_DIR, file));
            }
        }

        const freshFiles = await fs.readdir(RAW_TMP_DIR);
        for (const file of freshFiles) {
            await fs.rename(path.join(RAW_TMP_DIR, file), path.join(RAW_DIR, file));
        }

        console.log(`Replaced ${RAW_DIR} with ${freshFiles.length} fresh HTML pages.`);
    } finally {
        await fs.rm(RAW_TMP_DIR, { recursive: true, force: true });
    }
}

run().catch(error => {
    console.error('Download failed:', error.message);
    process.exit(1);
});
