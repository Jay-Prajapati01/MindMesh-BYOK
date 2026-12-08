# Connecting your AI keys

MindMesh uses your configured provider accounts for supported AI operations. Your providers may charge you separately based on their own pricing and your usage. A consumer chat subscription does not necessarily include API access. Check each provider's account, billing and current terms.

## What to connect

| Capability | Currently supported in MindMesh | Used for |
| --- | --- | --- |
| Language generation | Groq, Gemini, OpenAI, Anthropic or Mistral | Summaries, answers and other language tasks |
| Embeddings | Gemini, using the operator-configured model and dimension | Indexing content and semantic search |
| Transcription | Groq | Speech-to-text for supported audio and video processing |

The provider/model combination has to be supported by your account and by MindMesh. The same provider key can be used for more than one supported capability. Provider-based OCR and arbitrary per-user embedding model changes are not implemented.

A typical setup is a Gemini key for embeddings, a Groq key for transcription, and either of those or another supported provider for language generation. Before processing YouTube, Instagram or audio, the current application requires all three capabilities. PDFs, documents and web processing require language generation and embeddings; search requires embeddings; chat requires language generation and embeddings; compare requires language generation.

## Create and connect a key

1. Sign in to MindMesh and open **Plans → AI providers**. If you open a feature that needs setup, the app directs you to this page.
2. Open the official key page for your chosen provider, sign in, select or create a project where required, and create an API key:
   - [Google AI Studio API keys](https://aistudio.google.com/app/apikey) · [Gemini key guide](https://ai.google.dev/gemini-api/docs/api-key)
   - [Groq API keys](https://console.groq.com/keys) · [Groq quickstart](https://console.groq.com/docs/quickstart)
   - [OpenAI API keys](https://platform.openai.com/api-keys) · [OpenAI key guide](https://help.openai.com/en/articles/4936850-where-do-i-find-my-openai-api-key)
   - [Anthropic API keys](https://console.anthropic.com/settings/keys)
   - [Mistral API keys](https://console.mistral.ai/api-keys/) · [Mistral quickstart](https://docs.mistral.ai/getting-started/quickstarts/studio/activate-and-generate-api-key)
3. Check the provider's billing, spend limits and model access. Some providers show the full key only once.
4. Return to the matching provider card in MindMesh. Paste the key and choose **Connect securely**. The backend validates the key with the provider and stores it encrypted; a masked identifier is displayed afterward.
5. In **Choose resource routing**, select the language provider and model if needed, then choose **Use my key** for each capability you need. Repeat for other required providers.
6. Return to the feature and retry. Provider availability, model access and any charges are controlled by the provider; a successful key validation does not guarantee every later request succeeds.

## Update or remove a key

Use **Disconnect** on the provider card, then connect a replacement. Disconnecting a key removes its saved credential and disables its related routes until reconfigured. To fully revoke it, also delete or revoke the key in the provider's console. Never share keys in chats, screenshots, source code or support tickets. If exposed, revoke and replace them at the provider.

## Troubleshooting

- **Setup required:** saving a key and enabling a capability are separate steps. Check both.
- **Model list unavailable:** confirm the key works at the provider, has the right permissions and the provider service is available.
- **Embedding index not compatible:** contact the MindMesh operator; the index configuration is server-managed and switching models needs re-indexing.
- **Provider request failed:** check the key, rate limits, model access and provider billing. You can replace or reconnect your own key; there is no automatic platform-key fallback.
