document.addEventListener('DOMContentLoaded', () => {
    // DOM Elements
    const body = document.getElementById('products-body');
    const modal = document.getElementById('add-modal');
    const btnAdd = document.getElementById('add-product-btn');
    const btnClose = document.querySelector('.close-btn');
    const formAdd = document.getElementById('add-product-form');
    
    // Simulator Elements
    const simForm = document.getElementById('prediction-form');
    const riskText = document.getElementById('sim-risk-text');
    const riskFill = document.getElementById('sim-risk-fill');
    
    // Sliders
    const inputs = ['temp', 'hum', 'days'];
    inputs.forEach(id => {
        const slider = document.getElementById(`sim-${id}`);
        const valTxt = document.getElementById(`sim-${id}-val`);
        slider.addEventListener('input', () => {
            valTxt.textContent = slider.value;
        });
    });

    // Fetch and render products
    const loadProducts = async () => {
        try {
            const res = await fetch('/api/products');
            const products = await res.json();
            body.innerHTML = '';
            
            products.reverse().forEach(p => {
                const tr = document.createElement('tr');
                
                // Determine Risk badge
                let riskClass = 'risk-safe';
                if (p.spoilage_risk > 70) riskClass = 'risk-danger';
                else if (p.spoilage_risk > 30) riskClass = 'risk-warning';
                
                tr.innerHTML = `
                    <td><strong>${p.name}</strong></td>
                    <td><span class="badge">${p.category_name}</span></td>
                    <td>${p.temp}°C, ${p.humidity}% Hum</td>
                    <td>${p.expiry_date}</td>
                    <td><span class="risk-tag ${riskClass}">${p.spoilage_risk.toFixed(1)}%</span></td>
                `;
                body.appendChild(tr);
            });
        } catch (e) {
            console.error('Failed to load products', e);
        }
    };

    // Run NNDL Simulation
    simForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        // Prepare data
        const data = {
            category_id: document.getElementById('sim-category').value,
            temp: document.getElementById('sim-temp').value,
            humidity: document.getElementById('sim-hum').value,
            days_to_expiry: document.getElementById('sim-days').value
        };
        
        // Add loading state
        const submitBtn = simForm.querySelector('button[type="submit"]');
        const originalText = submitBtn.textContent;
        submitBtn.textContent = 'Processing...';
        submitBtn.disabled = true;

        try {
            const res = await fetch('/api/predict', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(data)
            });
            const result = await res.json();
            const risk = result.risk_percentage;
            
            // Animate meter
            riskText.textContent = `${risk.toFixed(1)}%`;
            riskFill.style.width = `${Math.min(risk, 100)}%`;
            
            if (risk > 70) riskFill.style.background = 'var(--danger)';
            else if (risk > 30) riskFill.style.background = 'var(--warning)';
            else riskFill.style.background = 'var(--safe)';
            
        } catch (error) {
            alert('Error running NNDL model');
        } finally {
            submitBtn.textContent = originalText;
            submitBtn.disabled = false;
        }
    });

    // Modal Logic
    btnAdd.onclick = () => { modal.classList.add('show'); };
    btnClose.onclick = () => { modal.classList.remove('show'); };
    window.onclick = (e) => { if (e.target == modal) modal.classList.remove('show'); };

    // Add new product
    formAdd.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const btn = formAdd.querySelector('button[type="submit"]');
        btn.textContent = 'Running Inference...';
        btn.disabled = true;

        const data = {
            name: document.getElementById('prod-name').value,
            category_id: document.getElementById('prod-category').value,
            temp: document.getElementById('prod-temp').value,
            humidity: document.getElementById('prod-humidity').value,
            expiry_date: document.getElementById('prod-expiry').value
        };

        try {
            await fetch('/api/products', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(data)
            });
            
            modal.classList.remove('show');
            formAdd.reset();
            loadProducts(); // refresh table
        } catch (error) {
            alert('Failed to add product');
        } finally {
            btn.textContent = 'Process via AI & Add';
            btn.disabled = false;
        }
    });

    // Initial load
    loadProducts();
});
