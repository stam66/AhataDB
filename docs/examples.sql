-- Ahata Core read-only examples. Results use the configured simulated date.

-- International display names and optional name components.
SELECT p.party_id, p.display_name, person.given_name, person.family_name, person.name_locale
FROM core_person person JOIN core_party p ON p.party_id = person.party_id
ORDER BY p.party_id LIMIT 20;

-- Current and former employees, using the directory view.
SELECT employee_id, display_name, employer_name, department_name, manager_name, is_active
FROM vw_core_employee_directory ORDER BY employee_id LIMIT 30;

-- Ahata's ownership hierarchy, including roots and depth.
SELECT t.root_organisation_id, t.depth, p.display_name
FROM vw_core_organisation_tree t JOIN core_party p ON p.party_id = t.organisation_id
ORDER BY t.root_organisation_id, t.depth, t.organisation_id;

-- Include departments that have no employees.
SELECT d.department_id, d.department_name, count(e.employee_id) AS employee_count
FROM core_department d LEFT JOIN core_employee e ON e.department_id = d.department_id
GROUP BY d.department_id, d.department_name ORDER BY d.department_id;

-- Multiple countries can share a currency; minor units are not always two decimals.
SELECT c.country_name, currency.currency_code, currency.minor_unit_digits
FROM core_country c JOIN core_country_currency cc ON cc.country_code = c.country_code
JOIN core_currency currency ON currency.currency_code = cc.currency_code
WHERE cc.is_primary = 1 ORDER BY c.country_code;
