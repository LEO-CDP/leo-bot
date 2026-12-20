(() => {
  "use strict";

  class DashboardConfig {
    constructor() {
      this.permissionEntities = [
        ["overview", "overview", "bi-grid"],
        ["enterprise-chat", "aiAgents", "bi-robot"],
        ["executive-brief", "executiveBrief", "bi-journal-richtext"],
        ["investment-pipeline", "investmentPipeline", "bi-graph-up-arrow"],
        ["project-performance", "projectPerformance", "bi-speedometer2"],
        ["legal-entities", "legalEntities", "bi-buildings"],
        ["projects", "projectsUnits", "bi-building"],
        ["units", "unitInventory", "bi-box-seam"],
        ["opportunities", "investmentOpportunities", "bi-bullseye"],
        ["metrics", "kpiCatalog", "bi-bar-chart-line"],
        ["knowledge-sources", "knowledgeSources", "bi-journal-check"],
        ["customer-profiles", "customerProfile", "bi-person-vcard"],
        ["surveys", "surveys", "bi-ui-checks-grid"],
        ["work-runs", "workflows", "bi-diagram-3"],
        ["audit-events", "auditLog", "bi-clipboard-data"],
        ["user-management", "userManagement", "bi-person-gear"]
      ];
      let rolePermissions = {};
      try {
        rolePermissions = JSON.parse(
          document.body.dataset.rolePermissions || "{}"
        );
      } catch (error) {
        console.warn("Unable to read dashboard role permission presets.", error);
      }
      this.rolePermissions = rolePermissions;
      this.roleOrder = Object.keys(rolePermissions);
      this.roleDescriptions = {
        "Super Admin": "Platform, tenant, identity, security configuration and operations.",
        "CEO / Executive": "Group-level strategy, executive reporting and approved business actions.",
        "Business Director": "Scoped business-unit, project, KPI, pipeline and team performance.",
        Sales: "Scoped lead, customer, project, inventory and sales operations.",
        "PR, Branding & Marketing": "Approved brand, PR, campaign, survey and marketing insight access.",
        HR: "Employee lifecycle, onboarding, offboarding, training and identity provisioning.",
        "IT & Security": "IAM, infrastructure, security monitoring, work runs and audit evidence.",
        Finance: "Budget, planning, cash-flow, forecast and cost analysis.",
        Accounting: "Invoices, receipts, bank data, reconciliation, debt and accounting reports.",
        "Legal & Compliance": "Contracts, legal obligations, compliance evidence and approval controls.",
        "Office Administration": "Office, asset, procurement support, logistics and internal workflows.",
        "Business Partner": "Time-limited external access to explicitly granted project resources."
      };
      const agentViews = {
        executive_overview: "overview",
        sales_project_performance: "project-performance",
        projects_inventory: "projects",
        unit_inventory: "units",
        investment_deals: "opportunities",
        legal_entities: "legal-entities",
        business_kpis: "metrics",
        profiles: "customer-profiles",
        surveys: "surveys"
      };
      this.roleCapabilities = Object.fromEntries(
        this.roleOrder.map(role => {
          const permissions = rolePermissions[role] || {};
          const views = this.permissionEntities
            .map(([entity]) => entity)
            .filter(entity => permissions[entity]?.view);
          return [role, {
            views,
            agents: Object.entries(agentViews)
              .filter(([, view]) => permissions[view]?.view)
              .map(([agent]) => agent)
          }];
        })
      );

      this.executiveConfig = {
        "executive-brief": {
          endpoint: "/executive/brief",
          titleKey: "executiveBrief",
          descriptionKey: "executiveBriefDescription"
        },
        "investment-pipeline": {
          endpoint: "/executive/investment-pipeline",
          titleKey: "investmentPipeline",
          descriptionKey: "investmentPipelineDescription"
        },
        "project-performance": {
          endpoint: "/executive/project-performance",
          titleKey: "projectPerformance",
          descriptionKey: "projectPerformanceDescription"
        }
      };
      
      this.moduleConfig = {
        "legal-entities": {
          resource: "legal-entities", titleKey: "legalEntities",
          descriptionKey: "legalEntitiesDescription",
          icon: "bi-buildings",
          columns: [["legal_name","legalName"],["legal_entity_code","code"],["status","status"],["default_currency","currency"],["parent_legal_entity_code","parent"],["updated_at","updated"]],
          filters: [["status","status",["active","inactive","merged","archived"]]]
        },
        "projects": {
          resource: "projects", titleKey: "projectsUnits",
          descriptionKey: "projectsDescription",
          icon: "bi-kanban",
          columns: [["name","project"],["project_code","code"],["legal_entity_code","legalEntity"],["status","lifecycle"],["sales_approval_status","salesApproval"],["city","location"],["updated_at","updated"]],
          filters: [["status","lifecycle",["draft","planning","selling","under_review","completed","archived"]],["sales_approval_status","salesApproval",["draft","pending_review","approved","suspended","withdrawn"]]]
        },
        "units": {
          resource: "units", titleKey: "unitInventory",
          descriptionKey: "unitsDescription",
          icon: "bi-box-seam",
          columns: [["unit_code","unit"],["project_id","project"],["block_code","block"],["unit_type","type"],["inventory_status","status"],["list_price","listPrice"],["status_as_of","statusAsOf"],["updated_at","updated"],["version","version"]],
          filters: [["inventory_status","inventory",["draft","available","hold","reserved","booking","contracted","sold","blocked","withdrawn"]],["is_public","publicEligibility",["true","false"]]]
        },
        "opportunities": {
          resource: "opportunities", titleKey: "investmentOpportunities",
          descriptionKey: "opportunitiesDescription",
          icon: "bi-bullseye",
          columns: [["name","opportunity"],["opportunity_code","code"],["owner_unit","ownerUnit"],["status","lifecycle"],["verification_status","verification"],["asking_price","askingPrice"],["updated_at","updated"]],
          filters: [["status","lifecycle",["new","screening","needs_input","ready_for_review","rejected","approved","converted","archived"]],["verification_status","verification",["unverified","partially_verified","verified","conflicting","stale"]]]
        },
        "metrics": {
          resource: "metrics", titleKey: "kpiCatalog",
          descriptionKey: "metricsDescription",
          icon: "bi-bar-chart-line",
          columns: [["name","metric"],["metric_code","code"],["category","category"],["unit","unitLabel"],["owner_unit","ownerUnit"],["status","status"],["version","version"],["freshness_sla_minutes","freshnessSla"],["updated_at","updated"]],
          filters: [
            ["category","category",["sales","cash","receivables","project","cost","legal","inventory"]],
            ["direction","direction",["higher","lower","target","none"]],
            ["owner_unit","ownerUnit",this.roleOrder],
            ["status","status",["draft","active","retired"]],
          ]
        },
        "knowledge-sources": {
          resource: "knowledge-sources", titleKey: "knowledgeSources",
          descriptionKey: "knowledgeSourcesDescription",
          icon: "bi-database-check",
          searchPlaceholderKey: "knowledgeSearchPlaceholder",
          columns: [["name","source"],["source_type","sourceType"],["status","ingestion"],["approval_status","approval"],["visibility_scope","visibility"],["chunk_count","indexedChunks"],["content_version","version"],["updated_at","updated"]],
          filters: [
            ["status","ingestion",["pending","processing","active","failed","archived"]],
            ["approval_status","approval",["draft","pending_review","approved","rejected","expired","withdrawn"]],
            ["visibility_scope","visibility",["internal","partner","public"]]
          ]
        },
        "audit-events": {
          resource: "audit-events", titleKey: "auditLog",
          descriptionKey: "auditDescription",
          icon: "bi-clipboard-data",
          columns: [["occurred_at","occurred"],["actor_subject","actor"],["action","action"],["entity_type","entity"],["entity_id","entityId"]],
          filters: []
        },
        "work-runs": {
          resource: "work-runs", titleKey: "processingJobs",
          descriptionKey: "processingJobsDescription",
          icon: "bi-cpu",
          searchPlaceholderKey: "processingJobSearchPlaceholder",
          columns: [["source_name","operation"],["source_file_name","sourceFile"],["status","status"],["progress","progress"],["started_at","started"],["updated_at","updated"]],
          filters: [["status","status",["queued","running","needs_input","ready_for_review","failed","cancelled","completed","superseded"]]]
        }
      };
      
      this.managementConfig = {
        "legal-entities": {
          fields: [
            ["legal_entity_code", "code", "text", true],
            ["legal_name", "legalName", "text", true],
            ["trading_name", "tradingName", "text"],
            ["registration_number", "registrationNumber", "text"],
            ["tax_code", "taxId", "text"],
            ["country", "country", "text", true, "Vietnam"],
            ["timezone", "timezone", "text", true, "Asia/Ho_Chi_Minh"],
            ["default_currency", "currency", "text", true, "VND"],
            ["parent_legal_entity_code", "parent", "relation"],
            ["status", "status", "select", true, "active", ["active", "inactive", "merged", "archived"]],
            ["metadata", "metadata", "json"],
          ],
          relation: "legal-entities",
          relationValue: "legal_entity_code",
          relationLabel: "legal_name",
        },
        "projects": {
          fields: [
            ["project_code", "code", "text", true],
            ["name", "project", "text", true],
            ["legal_entity_code", "legalEntity", "relation"],
            ["project_type", "type", "text"],
            ["status", "status", "select", true, "draft", ["draft", "planning", "selling", "under_review", "completed", "archived"]],
            ["sales_approval_status", "salesApproval", "select", true, "draft", ["draft", "pending_review", "approved", "suspended", "withdrawn"]],
            ["address", "address", "textarea"],
            ["district", "district", "text"],
            ["city", "city", "text"],
            ["region_id", "region", "text"],
            ["latitude", "latitude", "number"],
            ["longitude", "longitude", "number"],
            ["description", "description", "textarea"],
            ["published_at", "publishedAt", "datetime"],
            ["source_system", "source", "text"],
            ["source_record_id", "sourceRecord", "text"],
            ["source_updated_at", "sourceUpdated", "datetime"],
            ["attributes", "attributes", "json"],
          ],
        },
        "units": {
          fields: [
            ["unit_code", "unit", "text", true],
            ["project_id", "project", "relation", true],
            ["block_code", "block", "text"],
            ["floor_number", "floor", "number"],
            ["unit_type", "unitType", "select", false, "", [
              "house", "single_family_home", "apartment", "condominium",
              "studio", "loft", "co_living", "serviced_apartment", "duplex",
              "penthouse", "condotel", "townhouse", "semi_detached_house",
              "villa", "bungalow", "cottage", "cabin", "mobile_home",
              "shophouse", "mixed_use_building", "office", "coworking_space",
              "retail_space", "shopping_center", "restaurant", "medical_office",
              "clinic", "hotel_room", "resort_villa", "warehouse", "factory",
              "logistics_center", "flex_space", "data_center", "land_plot",
              "residential_land", "commercial_land", "agricultural_land",
              "farm", "development_site", "parking_space"
            ]],
            ["bedroom_count", "bedrooms", "number"],
            ["bathroom_count", "bathrooms", "number"],
            ["net_area_m2", "netArea", "number"],
            ["gross_area_m2", "grossArea", "number"],
            ["orientation", "orientation", "select", false, "", [
              "north", "north_east", "east", "south_east",
              "south", "south_west", "west", "north_west"
            ]],
            ["view_description", "view", "text"],
            ["address", "address", "textarea"],
            ["district", "district", "text"],
            ["city", "city", "text"],
            ["latitude", "latitude", "number"],
            ["longitude", "longitude", "number"],
            ["list_price", "listPrice", "number"],
            ["currency", "currency", "text", true, "VND"],
            ["price_version", "priceVersion", "number", false, 1],
            ["inventory_status", "inventory", "select", true, "draft", ["draft", "available", "hold", "reserved", "booking", "contracted", "sold", "blocked", "withdrawn"]],
            ["status_as_of", "statusAsOf", "datetime", true],
            ["is_public", "publicEligibility", "boolean"],
            ["source_system", "source", "text"],
            ["source_record_id", "sourceRecord", "text"],
            ["source_updated_at", "sourceUpdated", "datetime"],
            ["attributes", "attributes", "json"],
          ],
        },
        "opportunities": {
          fields: [
            ["opportunity_code", "code", "text", true],
            ["name", "opportunity", "text", true],
            ["legal_entity_code", "legalEntity", "relation", true],
            ["project_id", "linkedProject", "relation"],
            ["address", "address", "textarea", true],
            ["latitude", "latitude", "number"],
            ["longitude", "longitude", "number"],
            ["land_area_m2", "landArea", "number"],
            ["asking_price", "askingPrice", "number"],
            ["currency", "currency", "text", true, "VND"],
            ["owner_subject", "owner", "user-select", true],
            ["owner_unit", "ownerUnit", "select", true, "Business Director", this.roleOrder],
            ["status", "status", "select", true, "new", ["new", "screening", "needs_input", "ready_for_review", "rejected", "approved", "converted", "archived"]],
            ["verification_status", "verification", "select", true, "unverified", ["unverified", "partially_verified", "verified", "conflicting", "stale"]],
            ["source_system", "source", "text"],
            ["source_record_id", "sourceRecord", "text"],
            ["attributes", "attributes", "json"],
          ],
        },
        "metrics": {
          fields: [
            ["metric_code", "metricCode", "select", true, "", [
              "sales_contract_value", "cash_collected", "overdue_receivable",
              "project_progress", "project_cost_variance", "legal_due_obligations",
              "available_units", "reserved_units", "sold_units", "qualified_leads"
            ]],
            ["name", "metricName", "text", true],
            ["category", "category", "select", true, "sales", ["sales", "cash", "receivables", "project", "cost", "legal", "inventory"]],
            ["unit", "unitLabel", "select", false, "count", ["count", "percent", "VND", "USD", "ratio", "days"]],
            ["direction", "direction", "select", true, "higher", ["higher", "lower", "target", "none"]],
            ["aggregation_rule", "aggregationRule", "json"],
            ["freshness_sla_minutes", "freshnessSla", "number"],
            ["owner_unit", "ownerUnit", "select", true, "Sales", this.roleOrder],
            ["source_systems", "sourceSystems", "multi-select", false, "", [
              "crm_demo", "accounting_demo", "project_control_demo",
              "leobot_reports", "data_warehouse"
            ]],
            ["status", "status", "select", true, "active", ["draft", "active", "retired"]],
          ],
        },
        "knowledge-sources": {
          fields: [
            ["name", "sourceName", "text", true],
            ["source_type", "sourceType", "select", true, "uploaded_document", [
              "uploaded_document", "ebook", "image", "course_lecture",
              "presentation_slides", "textbook", "manual", "faq",
              "policy_document", "knowledge_base_article", "report_analytics",
              "research_paper", "white_paper", "news_article", "book_summary",
              "property_listing", "project_brochure", "floor_plan",
              "property_valuation", "market_analysis", "sales_contract",
              "lease_agreement", "zoning_approval", "construction_spec",
              "handover_document",
              "hotel_property_profile", "room_inventory", "travel_itinerary",
              "tour_package", "reservation_policy", "guest_review",
              "hospitality_sop", "destination_guide",
              "homestay_guesthouse_profile", "restaurant_profile",
              "cafe_bar_profile", "banquet_service", "travel_agency_profile",
              "travel_transport", "amusement_park_profile",
              "spa_wellness_profile", "cruise_profile", "event_service",
              "course_syllabus", "lesson_plan", "lecture_notes", "exam_paper",
              "student_handbook", "admissions_guide", "curriculum",
              "training_material",
              "dataset", "web_page", "code_repository", "api_documentation",
              "system_log", "conversation_log", "meeting_transcript",
              "social_media_post", "video_transcript", "audio_transcript", "other"
            ]],
            ["code_name", "code", "text"],
            ["uri", "sourceUrl", "text"],
            ["public_slug", "publicSlug", "text"],
            ["qr_label", "qrDisplayLabel", "text"],
            ["qr_enabled", "enableQr", "boolean"],
            ["owner_unit", "ownerUnit", "select", false, "Business Director", this.roleOrder],
            ["legal_entity_code", "legalEntity", "relation"],
            ["project_id", "linkedProject", "relation"],
            ["opportunity_id", "linkedOpportunity", "relation"],
            ["visibility_scope", "visibility", "select", true, "internal", ["internal"]],
            ["effective_from", "effectiveFrom", "datetime"],
            ["effective_until", "effectiveUntil", "datetime"],
            ["source_record_id", "sourceRecord", "text"],
            ["metadata", "metadata", "json"],
          ],
        },
      };
      
      this.customerProfileFields = [
        ["cdp_profile_id", "profileId", "text", true],
        ["full_name", "name", "text"],
        ["email", "email", "email"],
        ["phone", "phone", "tel"],
        ["country", "country", "text"],
        ["age", "age", "number"],
        ["gender", "gender", "text"],
        ["preferred_language", "language", "text"],
        ["profile_kind", "profileKind", "select", true, "customer", ["customer", "lead", "partner", "employee", "anonymous"]],
        ["profile_status", "status", "select", true, "active", ["active", "inactive", "archived", "blocked"]],
        ["data_classification", "classification", "select", false, "confidential", ["public", "internal", "confidential", "restricted"]],
        ["last_contact_at", "lastContact", "datetime"],
        ["metadata", "profileContext", "json"],
      ];
      
      
    }
  }

  window.LeoDashboardConfig = DashboardConfig;
})();
