import { expect, test } from '@playwright/test';

test.describe('PharmaTrack End-to-End Workflows', () => {
  test('authenticates user, uses global search, toggles dark mode, and inspects AI & Quality dashboards', async ({
    page,
  }) => {
    await page.route('**/api/v1/**', async (route) => {
      const url = route.request().url();
      const method = route.request().method();

      if (url.includes('/auth/login/') && method === 'POST') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            access: 'e2e-access-token',
            refresh: 'e2e-refresh-token',
            user: {
              id: 'u-e2e-1',
              email: 'admin@pharmatrack.test',
              first_name: 'Elena',
              last_name: 'Vance',
              full_name: 'Elena Vance',
              role: 'super_admin',
              is_active: true,
              is_verified: true,
            },
          }),
        });
        return;
      }

      if (url.includes('/notifications/unread-count/')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ success: true, data: { unread_count: 1, critical_unread: 1 } }),
        });
        return;
      }

      if (url.includes('/search/')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            success: true,
            data: {
              query: 'Amox',
              total_results: 1,
              counts_by_type: { medicines: 1 },
              results: [
                {
                  id: 'med-1',
                  entity_type: 'medicine',
                  title: 'Amoxil 500mg (MED-001)',
                  subtitle: 'Amoxicillin Capsule',
                  route: '/medicines',
                },
              ],
            },
          }),
        });
        return;
      }

      if (url.includes('/medicines/')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            count: 1,
            total_pages: 1,
            current_page: 1,
            page_size: 20,
            next: null,
            previous: null,
            results: [
              {
                id: 'med-1',
                sku: 'MED-001',
                generic_name: 'Amoxicillin',
                brand_name: 'Amoxil 500mg',
                category_name: 'Antibiotics',
                manufacturer_name: 'Apex Bio',
                dosage_form_name: 'Capsule',
                strength: '500mg',
                unit_price: '12.50',
                reorder_level: 50,
                storage_condition: 'ambient',
                cold_chain_required: false,
                is_active: true,
              },
            ],
          }),
        });
        return;
      }

      if (url.includes('/analytics/preprocess/')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            success: true,
            data: {
              is_synthetic_dataset: true,
              dataset_path: 'synthetic_pharma_demand.csv',
              raw_rows: 360,
              processed_rows: 360,
              train_rows: 288,
              test_rows: 72,
              train_date_range: ['2026-01-01', '2026-10-15'],
              test_date_range: ['2026-10-16', '2026-12-26'],
              feature_columns: ['lag_1', 'lag_7'],
              skus_covered: ['MED-001'],
            },
          }),
        });
        return;
      }

      if (url.includes('/analytics/xgboost-forecast/')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            success: true,
            data: {
              is_synthetic_dataset: true,
              limitations_note: 'Synthetic evaluation only; not clinically validated.',
              forecasts: [
                {
                  model_name: 'xgboost_regressor',
                  medicine_sku: 'MED-001',
                  horizon_days: 30,
                  predicted_daily_avg: 35.0,
                  predicted_total_demand: 1050.0,
                  holdout_mae: 2.5,
                  holdout_rmse: 3.4,
                  top_features: { lag_7: 0.5 },
                  daily_forecast: [
                    {
                      date: '2026-12-27',
                      predicted_quantity: 35.0,
                      confidence_lower: 29.0,
                      confidence_upper: 41.0,
                    },
                  ],
                },
              ],
            },
          }),
        });
        return;
      }

      if (url.includes('/analytics/evaluation/')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            success: true,
            data: {
              is_synthetic_dataset: true,
              split_strategy: 'chronological_80_20_no_shuffle',
              disclaimer: 'Not clinically validated.',
              evaluations: [],
            },
          }),
        });
        return;
      }

      if (url.includes('/analytics/reorder-recommendations/')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            success: true,
            data: { is_synthetic_dataset: true, horizon_days: 30, recommendations: [] },
          }),
        });
        return;
      }

      if (url.includes('/analytics/shortage-risk/')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            success: true,
            data: {
              is_synthetic_dataset: true,
              horizon_days: 30,
              critical_count: 0,
              shortage_predictions: [],
            },
          }),
        });
        return;
      }

      if (url.includes('/analytics/overstock-risk/')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            success: true,
            data: {
              is_synthetic_dataset: true,
              max_cover_days: 90,
              at_risk_count: 0,
              overstock_risks: [],
            },
          }),
        });
        return;
      }

      if (url.includes('/analytics/anomalies/')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            success: true,
            data: {
              method: 'modified_zscore_mad_and_isolation_forest',
              source: 'synthetic_demand_fallback',
              evaluated_count: 10,
              anomaly_count: 0,
              anomalies: [],
            },
          }),
        });
        return;
      }

      if (url.includes('/temperature-logs/summary/')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            success: true,
            data: { total_readings: 5, excursion_count: 1, compliance_rate_pct: 80.0 },
          }),
        });
        return;
      }

      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          count: 0,
          total_pages: 1,
          current_page: 1,
          page_size: 20,
          next: null,
          previous: null,
          results: [],
        }),
      });
    });

    // 1. Login flow
    await page.goto('/login');
    await page.getByLabel(/email/i).fill('admin@pharmatrack.test');
    await page.getByRole('textbox', { name: 'Password' }).fill('StrongPassword123!');
    await page.locator('#main-content').getByRole('button', { name: /sign in/i }).click();

    await expect(
      page.getByRole('heading', { name: 'Supply Chain Control Center' }),
    ).toBeVisible();
    await expect(page.getByText('Elena Vance')).toBeVisible();

    // 2. Toggle dark mode
    await page.getByRole('button', { name: /switch to dark mode/i }).click();
    await expect(page.locator('html')).toHaveClass(/dark/);

    // 3. Global search navigation to Medicines
    const searchInput = page.getByRole('searchbox', { name: /global search/i });
    await searchInput.fill('Amox');
    await page.getByRole('button', { name: /Amoxil 500mg/i }).click();
    await expect(page).toHaveURL(/\/medicines/);

    // 4. AI Analytics Forecast Dashboard
    await page.getByRole('link', { name: 'AI Forecasting' }).click();
    await expect(page.getByText('1050.0 units')).toBeVisible();
    await expect(page.getByText(/Synthetic Dataset Mode/i)).toBeVisible();

    // 5. Cold Chain & Quality Dashboard
    await page.getByRole('link', { name: 'Cold Chain & QC' }).click();
    await expect(page.getByText('80%')).toBeVisible();
  });
});
