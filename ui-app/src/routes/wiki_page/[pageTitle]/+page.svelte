<script>
  import { page } from "$app/state";
  
  const { pageTitle } = page.params;
  let { data } = $props()
  
  async function getContent() {
    let res = await fetch(`${data.api.domain}/page/${pageTitle}`)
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
