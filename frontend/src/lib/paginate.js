/**
 * Generic pagination helper.
 * Fetches all pages using an offset/skip parameter until a page returns fewer than pageSize items,
 * or until maxPages is reached.
 *
 * @template T
 * @param {(params: { skip: number, limit: number }) => Promise<T[]>} fetchPage - Async function returning an array of items
 * @param {number} [pageSize=500] - Number of items requested per page
 * @param {number} [maxPages=20] - Safety ceiling to prevent infinite loops
 * @returns {Promise<T[]>} - Flat array of all accumulated items
 */
export async function fetchAllPages(fetchPage, pageSize = 500, maxPages = 20) {
  const allResults = [];
  let page = 0;

  while (page < maxPages) {
    const skip = page * pageSize;
    const items = await fetchPage({ skip, limit: pageSize });

    if (!Array.isArray(items) || items.length === 0) {
      break;
    }

    allResults.push(...items);

    if (items.length < pageSize) {
      break;
    }

    page += 1;
  }

  return allResults;
}
