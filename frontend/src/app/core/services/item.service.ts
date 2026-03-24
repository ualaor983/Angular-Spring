import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { environment } from '../../../environments/environment';
import { ItemDetail, ItemSearchFilters, ItemSummary, PageResponse } from '../models/item.models';

@Injectable({ providedIn: 'root' })
export class ItemService {
  private readonly http = inject(HttpClient);
  private readonly apiUrl = `${environment.apiBaseUrl}/items`;

  getItems(page = 0, size = 20): Observable<PageResponse<ItemSummary>> {
    const params = new HttpParams()
      .set('page', page)
      .set('size', size);

    return this.http.get<PageResponse<ItemSummary>>(this.apiUrl, { params });
  }

  searchItems(filters: ItemSearchFilters): Observable<PageResponse<ItemSummary>> {
    let params = new HttpParams()
      .set('page', filters.page ?? 0)
      .set('size', filters.size ?? 20);

    if (filters.name?.trim()) {
      params = params.set('name', filters.name.trim());
    }

    if (filters.station?.trim()) {
      params = params.set('station', filters.station.trim());
    }

    return this.http.get<PageResponse<ItemSummary>>(`${this.apiUrl}/search`, { params });
  }

  getItemById(itemId: number): Observable<ItemDetail> {
    return this.http.get<ItemDetail>(`${this.apiUrl}/${itemId}`);
  }
}
