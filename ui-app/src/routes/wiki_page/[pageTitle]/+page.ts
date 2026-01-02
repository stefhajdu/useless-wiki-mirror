import { PUBLIC_API_LOCAL, PUBLIC_API_DOMAIN } from '$env/static/public';

export async function load() {
  return {
    api: {
      domain: PUBLIC_API_DOMAIN === 'empty' ? PUBLIC_API_LOCAL : PUBLIC_API_DOMAIN
    }
  };
}
