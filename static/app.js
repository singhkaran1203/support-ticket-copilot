const form = document.getElementById('ticket-form');
const textarea = document.getElementById('ticket');
const count = document.getElementById('char-count');
const button = document.getElementById('analyze-button');
const empty = document.getElementById('empty-state');
const loading = document.getElementById('loading-state');
const error = document.getElementById('error-state');
const results = document.getElementById('results');

const samples = {
  slack: 'Our Slack channel stopped receiving project updates after we reconnected the integration. How can we fix it?',
  billing: 'Our company card was declined and the subscription charge failed. How can the owner update the payment method?',
  export: 'I downloaded the task CSV, but several older tasks are missing from the export. What should I check?'
};

function element(tag, className, value) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (value !== undefined) node.textContent = value;
  return node;
}

function show(node) { node.classList.remove('hidden'); }
function hide(node) { node.classList.add('hidden'); }

function render(data) {
  document.getElementById('category').textContent = data.category;
  document.getElementById('reason').textContent = data.reason;
  document.getElementById('method-classification').textContent = data.methods.classification;
  document.getElementById('method-retrieval').textContent = data.methods.retrieval;
  document.getElementById('draft').value = data.draft;

  const list = document.getElementById('articles');
  list.replaceChildren();
  if (!data.articles.length) {
    list.append(element('p', 'article-summary', 'No relevant article found. The draft asks for more details.'));
  }
  for (const article of data.articles) {
    const card = element('div', 'article');
    const head = element('div', 'article-head');
    head.append(element('span', 'article-id', article.id), element('span', 'article-title', article.title));
    card.append(head, element('p', 'article-summary', article.summary));
    const details = element('details');
    details.append(element('summary', '', 'View source steps'));
    const steps = element('ol');
    for (const step of article.steps) steps.append(element('li', '', step));
    details.append(steps);
    card.append(details);
    list.append(card);
  }
}

textarea.addEventListener('input', () => { count.textContent = `${textarea.value.length} / 5000`; });
document.querySelectorAll('[data-sample]').forEach(sampleButton => {
  sampleButton.addEventListener('click', () => {
    textarea.value = samples[sampleButton.dataset.sample];
    textarea.dispatchEvent(new Event('input'));
    textarea.focus();
  });
});

form.addEventListener('submit', async event => {
  event.preventDefault();
  const ticket = textarea.value.trim();
  if (ticket.length < 12) { textarea.setCustomValidity('Please enter at least 12 characters.'); textarea.reportValidity(); return; }
  textarea.setCustomValidity('');
  hide(empty); hide(error); hide(results); show(loading);
  button.disabled = true;
  try {
    const response = await fetch('/api/analyze', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ticket })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Analysis failed.');
    render(data); hide(loading); show(results);
  } catch (caught) {
    error.textContent = caught.message;
    hide(loading); show(error);
  } finally {
    button.disabled = false;
  }
});

document.getElementById('copy-button').addEventListener('click', async event => {
  await navigator.clipboard.writeText(document.getElementById('draft').value);
  const previous = event.target.textContent;
  event.target.textContent = 'Copied';
  setTimeout(() => { event.target.textContent = previous; }, 1600);
});
