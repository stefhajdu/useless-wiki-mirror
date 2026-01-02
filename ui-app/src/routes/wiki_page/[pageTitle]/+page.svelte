<script>
  import { page } from "$app/state";
  const { pageTitle } = page.params;

  async function getContent() {
    let res = await fetch(`http://127.0.0.1:8000/page/${pageTitle}`)
    return res.text()
  }

  let pageHtmlPromise = getContent()
</script>

{#await pageHtmlPromise}
  <p>Downloading page</p>
{:then value}
  <div>{@html value}</div>
{:catch error}
  <p>Something went wrong: {error.message}</p>
{/await}
