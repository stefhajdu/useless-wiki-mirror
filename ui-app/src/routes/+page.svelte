<script lang="ts">

import { page } from "$app/state";

let { data } = $props()

let hostDomain = data.host.domain === "empty" ? page.url.href : data.host.domain

let query = $state("")
let searchResults = $state({})
let parsedResults = $derived.by(() => {
    if (searchResults.hasOwnProperty("hits")) {
        let results = []
        // @ts-ignore
        for (let hit of searchResults.hits.hits) {
            let title = hit["fields"]["page_title"][0]
            let intro = hit["fields"]["page_intro"][0]
            results.push({
                title: title,
                intro: intro
            })
        }
        return results
    } else {
        return []
    }
})
</script>

<form>
  <label for="search" class="mb-2 text-sm font-medium text-gray-900 sr-only dark:text-white"
    >Search</label
  >
  <div class="relative">
    <div class="absolute inset-y-0 start-0 flex items-center ps-3 pointer-events-none">
      <svg
        class="w-4 h-4 text-body"
        aria-hidden="true"
        xmlns="http://www.w3.org/2000/svg"
        width="24"
        height="24"
        fill="none"
        viewBox="0 0 24 24"
        ><path
          stroke="currentColor"
          stroke-linecap="round"
          stroke-width="2"
          d="m21 21-3.5-3.5M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0Z"
        /></svg
      >
    </div>
    <input
      type="search"
      bind:value={query}
      id="search"
      class="block w-full p-3 ps-9 bg-neutral-secondary-medium border border-default-medium text-heading text-sm rounded-base focus:ring-brand focus:border-brand shadow-xs placeholder:text-body"
      placeholder="Search"
    />
    <button
      type="button"
      class="absolute end-1.5 bottom-1.5 text-white bg-brand hover:bg-brand-strong box-border border border-transparent focus:ring-4 focus:ring-brand-medium shadow-xs font-medium leading-5 rounded text-xs px-3 py-1.5 focus:outline-none"
      onclick={async () => {
        let response = await fetch(`${data.api.domain}/index_search`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json'
          },
          body: JSON.stringify({
            index: 'en-wiki',
            text: query,
            start: 0,
            page_size: 10
          })
        });
        searchResults = await response.json();
      }}>Search</button
    >
  </div>
</form>

{#if parsedResults.length !== 0}
  <h3>Results:</h3>

  {#each parsedResults as res}
    <p>
      <a
        target="_blank"
        rel="noopener noreferrer"
        class="font-medium text-fg-brand hover:underline"
        href={`${hostDomain}wiki_page/${res['title'].replace(' ', '_')}`}>{res['title']}</a
      >
    </p>
  {/each}
{/if}
