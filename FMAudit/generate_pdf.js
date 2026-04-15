const puppeteer = require('puppeteer');

(async () => {
    const args = process.argv.slice(2);
    const auditId = args[0]; // Get the audit ID passed as an argument

    const browser = await puppeteer.launch();
    const page = await browser.newPage();

    // Navigate to the auditsummary page with the correct audit ID
    await page.goto(`http://localhost:8000/auditsummary/${auditId}`, {
        waitUntil: 'networkidle0',
    });

    // Wait for charts and images to render
    await page.waitForSelector('#type-chart');

    // Generate PDF
    await page.pdf({
        path: `media/AuditSummary_${auditId}.pdf`,
        format: 'A4',
        printBackground: true,
        preferCSSPageSize: true,
    });

    console.log('PDF generated successfully');
    await browser.close();
})();
