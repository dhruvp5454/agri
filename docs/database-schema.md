# AgriSathi database schema

Generated from the live Django model registry, so it matches `backend/*/models.py` and the
migrations that create these tables. Regenerate with `python generate_schema_doc.py` from
`backend/` instead of editing rows by hand.


## `accounts` - 3 model(s)

### `FarmerProfile` -> table `accounts_farmerprofile`

One profile per user; created automatically on registration.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `user` | OneToOneField | unique | -> `auth_user` |
| `full_name` | CharField | blank |  |
| `phone` | CharField | blank |  |
| `location` | CharField | blank |  |
| `state` | CharField | blank |  |
| `preferred_language` | CharField | =FarmerProfile.Language.EN |  |
| `theme_preference` | CharField | =FarmerProfile.Theme.SYSTEM |  |
| `farming_experience_years` | PositiveIntegerField | =0 |  |
| `avatar` | FileField | null, blank |  |
| `active_role` | CharField | =Role.FARMER |  |
| `account_state` | CharField | =FarmerProfile.AccountState.ACTIVE |  |
| `account_state_reason` | CharField | blank |  |
| `account_state_changed_at` | DateTimeField | null, blank |  |

### `UserRole` -> table `accounts_userrole`

One grant of a workspace to a user. Multiple rows per user = multi-role account.

| field | type | flags | relation / note |
|---|---|---|---|
| `decisions` | ForeignKey | null | -> `adminpanel_verificationdecision`, on_delete=SET_NULL |
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `user` | ForeignKey | - | -> `auth_user` |
| `role` | CharField | - |  |
| `is_approved` | BooleanField | =True |  |
| `granted_by` | ForeignKey | null, blank | -> `auth_user` |
| `note` | CharField | blank |  |
| `verified_at` | DateTimeField | null, blank |  |
| `expires_at` | DateField | null, blank |  |

Constraints: UniqueConstraint `unique_role_per_user`

### `AccountDeletionRequest` -> table `accounts_accountdeletionrequest`

An account owner's request to close the account, reviewed by an administrator.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `user` | OneToOneField | unique | -> `auth_user` |
| `reason` | CharField | blank |  |
| `status` | CharField | =AccountDeletionRequest.Status.PENDING |  |
| `reviewed_by` | ForeignKey | null, blank | -> `auth_user` |
| `reviewed_at` | DateTimeField | null, blank |  |
| `review_note` | CharField | blank |  |


## `farms` - 1 model(s)

### `Farm` -> table `farms_farm`

Farm(id, created_at, updated_at, owner, name, location, village, district, state, latitude, longitude, area, area_unit, soil_type, irrigation_method, notes)

| field | type | flags | relation / note |
|---|---|---|---|
| `crops` | ForeignKey | null | -> `crops_crop`, on_delete=CASCADE |
| `crop_recommendations` | ForeignKey | null | -> `recommendations_croprecommendation`, on_delete=SET_NULL |
| `weather_records` | ForeignKey | null | -> `weather_weatherrecord`, on_delete=CASCADE |
| `weather_alerts` | ForeignKey | null | -> `weather_weatheralert`, on_delete=CASCADE |
| `soil_tests` | ForeignKey | null | -> `soil_soiltest`, on_delete=CASCADE |
| `irrigation_schedules` | ForeignKey | null | -> `irrigation_irrigationschedule`, on_delete=CASCADE |
| `irrigation_devices` | ForeignKey | null | -> `irrigation_device`, on_delete=CASCADE |
| `tasks` | ForeignKey | null | -> `calendar_tasks_farmtask`, on_delete=SET_NULL |
| `listings` | ForeignKey | null | -> `marketplace_producelisting`, on_delete=SET_NULL |
| `transactions` | ForeignKey | null | -> `farm_finance_transaction`, on_delete=SET_NULL |
| `transport_requests` | ForeignKey | null | -> `logistics_transportrequest`, on_delete=SET_NULL |
| `field_visits` | ForeignKey | null | -> `field_operations_fieldvisit`, on_delete=SET_NULL |
| `crop_observations` | ForeignKey | null | -> `field_operations_cropobservation`, on_delete=CASCADE |
| `follow_ups` | ForeignKey | null | -> `field_operations_followuptask`, on_delete=SET_NULL |
| `support_tickets` | ForeignKey | null | -> `support_ticket`, on_delete=SET_NULL |
| `insurance_policies` | ForeignKey | null | -> `insurance_insurancepolicy`, on_delete=SET_NULL |
| `produce_batches` | ForeignKey | null | -> `traceability_producebatch`, on_delete=SET_NULL |
| `season_plans` | ForeignKey | null | -> `planning_seasonplan`, on_delete=CASCADE |
| `planning_risk_flags` | ForeignKey | null | -> `planning_riskflag`, on_delete=CASCADE |
| `copilot_briefs` | ForeignKey | null | -> `copilot_copilotbrief`, on_delete=SET_NULL |
| `farm_actions` | ForeignKey | null | -> `action_planner_farmaction`, on_delete=CASCADE |
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `owner` | ForeignKey | - | -> `auth_user` |
| `name` | CharField | - |  |
| `location` | CharField | - |  |
| `village` | CharField | blank |  |
| `district` | CharField | blank |  |
| `state` | CharField | blank |  |
| `latitude` | DecimalField | null, blank |  |
| `longitude` | DecimalField | null, blank |  |
| `area` | DecimalField | - |  |
| `area_unit` | CharField | =Farm.AreaUnit.ACRE |  |
| `soil_type` | CharField | =Farm.SoilType.LOAMY |  |
| `irrigation_method` | CharField | =Farm.Irrigation.RAINFED |  |
| `notes` | TextField | blank |  |

Indexes: `farms_farm_owner_i_ea8972_idx`
Constraints: UniqueConstraint `unique_farm_name_per_owner`


## `crops` - 1 model(s)

### `Crop` -> table `crops_crop`

Crop(id, created_at, updated_at, farm, crop_name, variety, season, planted_date, expected_harvest_date, harvested_date, area, area_unit, status, notes)

| field | type | flags | relation / note |
|---|---|---|---|
| `irrigation_schedules` | ForeignKey | null | -> `irrigation_irrigationschedule`, on_delete=SET_NULL |
| `tasks` | ForeignKey | null | -> `calendar_tasks_farmtask`, on_delete=SET_NULL |
| `transactions` | ForeignKey | null | -> `farm_finance_transaction`, on_delete=SET_NULL |
| `farm_actions` | ForeignKey | null | -> `action_planner_farmaction`, on_delete=SET_NULL |
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `farm` | ForeignKey | - | -> `farms_farm` |
| `crop_name` | CharField | - |  |
| `variety` | CharField | blank |  |
| `season` | CharField | =Crop.Season.KHARIF |  |
| `planted_date` | DateField | null, blank |  |
| `expected_harvest_date` | DateField | null, blank |  |
| `harvested_date` | DateField | null, blank |  |
| `area` | DecimalField | null, blank |  |
| `area_unit` | CharField | blank |  |
| `status` | CharField | =Crop.Status.ACTIVE |  |
| `notes` | TextField | blank |  |

Indexes: `crops_crop_farm_id_f0856c_idx`, `crops_crop_expecte_19f12c_idx`


## `soil` - 1 model(s)

### `SoilTest` -> table `soil_soiltest`

A soil health test record per farm/lab with server-side range validation.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `farmer` | ForeignKey | - | -> `auth_user` |
| `farm` | ForeignKey | - | -> `farms_farm` |
| `test_date` | DateField | - |  |
| `ph` | DecimalField | - |  |
| `nitrogen` | DecimalField | - |  |
| `phosphorus` | DecimalField | - |  |
| `potassium` | DecimalField | - |  |
| `organic_carbon` | DecimalField | - |  |
| `sulfur` | DecimalField | null, blank |  |
| `zinc` | DecimalField | null, blank |  |
| `iron` | DecimalField | null, blank |  |
| `ec` | DecimalField | null, blank |  |
| `lab_name` | CharField | blank |  |
| `notes` | TextField | blank |  |

Indexes: `soil_soilte_farmer__59fe77_idx`


## `weather` - 2 model(s)

### `WeatherRecord` -> table `weather_weatherrecord`

Cached weather observation/forecast snapshot for a farm (>=30 min cache).

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `farm` | ForeignKey | - | -> `farms_farm` |
| `latitude` | DecimalField | - |  |
| `longitude` | DecimalField | - |  |
| `current` | JSONField | blank |  |
| `daily` | JSONField | blank |  |
| `fetched_at` | DateTimeField | - |  |
| `alerts_evaluated_at` | DateTimeField | null, blank |  |

Indexes: `weather_wea_farm_id_712d9a_idx`

### `WeatherAlert` -> table `weather_weatheralert`

Model-generated alert derived from the latest cached forecast.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `farmer` | ForeignKey | - | -> `auth_user` |
| `farm` | ForeignKey | null, blank | -> `farms_farm` |
| `alert_type` | CharField | - |  |
| `severity` | CharField | =WeatherAlert.Severity.MEDIUM |  |
| `message` | TextField | - |  |
| `source` | CharField | ='forecast-model (not an official emergency warning)' |  |
| `is_read` | BooleanField | =False |  |
| `date_bucket` | DateField | - |  |

Indexes: `weather_wea_farmer__324dab_idx`
Constraints: UniqueConstraint `unique_weather_alert_per_farm_type_day`


## `irrigation` - 4 model(s)

### `IrrigationSchedule` -> table `irrigation_irrigationschedule`

A recurring irrigation plan for a farm (and optionally one plot/crop).

| field | type | flags | relation / note |
|---|---|---|---|
| `events` | ForeignKey | null | -> `irrigation_irrigationevent`, on_delete=CASCADE |
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `farmer` | ForeignKey | - | -> `auth_user` |
| `farm` | ForeignKey | - | -> `farms_farm` |
| `crop` | ForeignKey | null, blank | -> `crops_crop` |
| `method` | CharField | - |  |
| `frequency_days` | PositiveIntegerField | - |  |
| `amount_note` | TextField | blank |  |
| `assumptions` | TextField | blank |  |
| `active` | BooleanField | =True |  |
| `next_due_date` | DateField | - |  |

Indexes: `irrigation__farmer__30e7ed_idx`

### `IrrigationEvent` -> table `irrigation_irrigationevent`

One completed irrigation session against a schedule.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `schedule` | ForeignKey | - | -> `irrigation_irrigationschedule` |
| `done_date` | DateField | - |  |
| `water_amount` | DecimalField | null, blank |  |
| `notes` | TextField | blank |  |

Indexes: `irrigation__schedul_474403_idx`

### `Device` -> table `irrigation_device`

A soil-moisture/weather node the farmer registered for one farm.

| field | type | flags | relation / note |
|---|---|---|---|
| `readings` | ForeignKey | null | -> `irrigation_sensorreading`, on_delete=CASCADE |
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `farmer` | ForeignKey | - | -> `auth_user` |
| `farm` | ForeignKey | - | -> `farms_farm` |
| `name` | CharField | - |  |
| `device_id` | CharField | unique |  |
| `key_hash` | CharField | - |  |
| `mode` | CharField | =Device.Mode.REAL |  |
| `active` | BooleanField | =True |  |
| `last_seen_at` | DateTimeField | null, blank |  |
| `notes` | TextField | blank |  |

Indexes: `irrigation__farmer__d562c6_idx`

### `SensorReading` -> table `irrigation_sensorreading`

One timestamped measurement posted by a registered device.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `device` | ForeignKey | - | -> `irrigation_device` |
| `soil_moisture` | DecimalField | null, blank |  |
| `temperature` | DecimalField | null, blank |  |
| `humidity` | DecimalField | null, blank |  |
| `pump_status` | CharField | =SensorReading.PumpStatus.UNKNOWN |  |
| `recorded_at` | DateTimeField | - |  |
| `source` | CharField | =SensorReading.Source.DEVICE |  |

Indexes: `irrigation__device__76b941_idx`


## `calendar_tasks` - 1 model(s)

### `FarmTask` -> table `calendar_tasks_farmtask`

A calendar task for the farmer. Overdue status is computed, never stored.

| field | type | flags | relation / note |
|---|---|---|---|
| `source_action` | OneToOneField | null | -> `action_planner_farmaction`, on_delete=SET_NULL |
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `farmer` | ForeignKey | - | -> `auth_user` |
| `farm` | ForeignKey | null, blank | -> `farms_farm` |
| `crop` | ForeignKey | null, blank | -> `crops_crop` |
| `title` | CharField | - |  |
| `description` | TextField | blank |  |
| `task_type` | CharField | =FarmTask.TaskType.OTHER |  |
| `due_date` | DateField | - |  |
| `priority` | CharField | =FarmTask.Priority.MEDIUM |  |
| `status` | CharField | =FarmTask.Status.PENDING |  |
| `completed_at` | DateTimeField | null, blank |  |
| `notes` | TextField | blank |  |

Indexes: `calendar_ta_farmer__5eca82_idx`, `calendar_ta_due_dat_c6db47_idx`


## `recommendations` - 1 model(s)

### `CropRecommendation` -> table `recommendations_croprecommendation`

One stored AI crop recommendation (the farmer's prediction history).

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `farmer` | ForeignKey | - | -> `auth_user` |
| `farm` | ForeignKey | null, blank | -> `farms_farm` |
| `nitrogen` | DecimalField | - |  |
| `phosphorus` | DecimalField | - |  |
| `potassium` | DecimalField | - |  |
| `temperature` | DecimalField | - |  |
| `humidity` | DecimalField | - |  |
| `soil_ph` | DecimalField | - |  |
| `rainfall` | DecimalField | - |  |
| `inputs` | JSONField | blank |  |
| `top_recommendations` | JSONField | blank |  |
| `recommended_crop` | CharField | - |  |
| `model_version` | CharField | blank |  |

Indexes: `recommendat_farmer__f7ca80_idx`, `recommendat_recomme_54e10b_idx`


## `disease_detection` - 1 model(s)

### `Prediction` -> table `disease_detection_prediction`

One photo-analysis attempt in the farmer's disease-detection history.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `farmer` | ForeignKey | - | -> `auth_user` |
| `image` | FileField | - |  |
| `crop_hint` | CharField | blank |  |
| `disease_name` | CharField | blank |  |
| `confidence` | DecimalField | null, blank |  |
| `raw_result` | JSONField | blank |  |
| `status` | CharField | =Prediction.Status.OK |  |

Indexes: `disease_det_farmer__79df72_idx`, `disease_det_status_36dfc6_idx`


## `assistant` - 2 model(s)

### `Conversation` -> table `assistant_conversation`

A chat thread owned by one farmer.

| field | type | flags | relation / note |
|---|---|---|---|
| `messages` | ForeignKey | null | -> `assistant_message`, on_delete=CASCADE |
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `farmer` | ForeignKey | - | -> `auth_user` |
| `title` | CharField | blank |  |
| `language` | CharField | =Conversation.Language.EN |  |

Indexes: `assistant_c_farmer__079af8_idx`

### `Message` -> table `assistant_message`

One turn in a conversation, labelled with how it was answered.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `conversation` | ForeignKey | - | -> `assistant_conversation` |
| `role` | CharField | - |  |
| `content` | TextField | - |  |
| `mode` | CharField | =Message.Mode.FALLBACK |  |
| `knowledge_entry` | CharField | blank |  |
| `provider_model` | CharField | blank |  |

Indexes: `assistant_m_convers_dbe832_idx`, `assistant_m_role_34372f_idx`


## `market_prices` - 1 model(s)

### `MarketPrice` -> table `market_prices_marketprice`

Mandi (market yard) price observation for a crop on a given date.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `crop_name` | CharField | - |  |
| `market` | CharField | - |  |
| `state` | CharField | - |  |
| `district` | CharField | blank |  |
| `min_price` | DecimalField | - |  |
| `max_price` | DecimalField | - |  |
| `modal_price` | DecimalField | - |  |
| `unit` | CharField | =MarketPrice.Unit.QUINTAL |  |
| `obs_date` | DateField | - |  |
| `source` | CharField | ='sample-seed' |  |
| `fetched_at` | DateTimeField | - |  |

Indexes: `market_pric_crop_na_a2128f_idx`, `market_pric_state_b1a279_idx`, `market_pric_obs_dat_5bf8fe_idx`
Constraints: UniqueConstraint `uniq_marketprice_crop_market_unit_date`


## `marketplace` - 3 model(s)

### `ProduceListing` -> table `marketplace_producelisting`

A farmer's produce up for sale on the marketplace.

| field | type | flags | relation / note |
|---|---|---|---|
| `inquiries` | ForeignKey | null | -> `marketplace_listinginquiry`, on_delete=CASCADE |
| `reviews` | ForeignKey | null | -> `marketplace_listingreview`, on_delete=CASCADE |
| `orders` | ForeignKey | null | -> `orders_order`, on_delete=CASCADE |
| `traceability_batches` | ForeignKey | null | -> `traceability_producebatch`, on_delete=SET_NULL |
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `seller` | ForeignKey | - | -> `auth_user` |
| `farm` | ForeignKey | null, blank | -> `farms_farm` |
| `crop_name` | CharField | - |  |
| `description` | TextField | blank |  |
| `variety` | CharField | blank |  |
| `quantity` | DecimalField | - |  |
| `unit` | CharField | =ProduceListing.Unit.QUINTAL |  |
| `price_per_unit` | DecimalField | - |  |
| `harvest_date` | DateField | null, blank |  |
| `location` | CharField | - |  |
| `state` | CharField | - |  |
| `status` | CharField | =ProduceListing.Status.AVAILABLE |  |
| `photos` | FileField | null, blank |  |

Indexes: `marketplace_crop_na_34cb09_idx`, `marketplace_state_7b8c1b_idx`

### `ListingInquiry` -> table `marketplace_listinginquiry`

A buyer's question about one listing, answered by its seller.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `listing` | ForeignKey | - | -> `marketplace_producelisting` |
| `buyer` | ForeignKey | - | -> `auth_user` |
| `seller` | ForeignKey | - | -> `auth_user` |
| `message` | TextField | - |  |
| `reply` | TextField | blank |  |
| `replied_at` | DateTimeField | null, blank |  |
| `status` | CharField | =ListingInquiry.Status.OPEN |  |

Indexes: `marketplace_seller__1aacd1_idx`, `marketplace_buyer_i_8351f2_idx`

### `ListingReview` -> table `marketplace_listingreview`

One review per completed order, written by its buyer.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `order` | OneToOneField | unique | -> `orders_order` |
| `listing` | ForeignKey | - | -> `marketplace_producelisting` |
| `buyer` | ForeignKey | - | -> `auth_user` |
| `seller` | ForeignKey | - | -> `auth_user` |
| `rating` | PositiveSmallIntegerField | - |  |
| `comment` | TextField | blank |  |
| `seller_reply` | TextField | blank |  |

Indexes: `marketplace_listing_51a2e8_idx`, `marketplace_seller__16ba27_idx`
Constraints: CheckConstraint `marketplace_review_rating_1_5`


## `orders` - 3 model(s)

### `DeliveryAddress` -> table `orders_deliveryaddress`

A buyer's saved delivery address. One of them may be the default.

| field | type | flags | relation / note |
|---|---|---|---|
| `orders` | ForeignKey | null | -> `orders_order`, on_delete=SET_NULL |
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `user` | ForeignKey | - | -> `auth_user` |
| `label` | CharField | blank |  |
| `recipient_name` | CharField | - |  |
| `phone` | CharField | - |  |
| `line1` | CharField | - |  |
| `line2` | CharField | blank |  |
| `city` | CharField | - |  |
| `state` | CharField | - |  |
| `pincode` | CharField | blank |  |
| `is_default` | BooleanField | =False |  |

Indexes: `orders_deli_user_id_3b975f_idx`

### `Order` -> table `orders_order`

A purchase request against a marketplace listing.

| field | type | flags | relation / note |
|---|---|---|---|
| `review` | OneToOneField | null | -> `marketplace_listingreview`, on_delete=CASCADE |
| `status_events` | ForeignKey | null | -> `orders_orderstatusevent`, on_delete=CASCADE |
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `listing` | ForeignKey | - | -> `marketplace_producelisting` |
| `buyer` | ForeignKey | - | -> `auth_user` |
| `seller` | ForeignKey | - | -> `auth_user` |
| `quantity` | DecimalField | - |  |
| `agreed_unit_price` | DecimalField | - |  |
| `total` | DecimalField | - |  |
| `status` | CharField | =Order.Status.PENDING |  |
| `buyer_message` | TextField | blank |  |
| `delivery_address` | ForeignKey | null, blank | -> `orders_deliveryaddress` |
| `delivery_name` | CharField | blank |  |
| `delivery_phone` | CharField | blank |  |
| `delivery_address_text` | CharField | blank |  |

Indexes: `orders_orde_buyer_i_4389c9_idx`, `orders_orde_seller__c90b9c_idx`

### `OrderStatusEvent` -> table `orders_orderstatusevent`

Append-only audit trail of every order status transition.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `order` | ForeignKey | - | -> `orders_order` |
| `from_status` | CharField | blank |  |
| `to_status` | CharField | - |  |
| `actor` | ForeignKey | null, blank | -> `auth_user` |


## `equipment` - 4 model(s)

### `Equipment` -> table `equipment_equipment`

Farm equipment offered for rent by its owner.

| field | type | flags | relation / note |
|---|---|---|---|
| `bookings` | ForeignKey | null | -> `equipment_booking`, on_delete=CASCADE |
| `maintenance_records` | ForeignKey | null | -> `equipment_maintenancerecord`, on_delete=CASCADE |
| `reviews` | ForeignKey | null | -> `equipment_equipmentreview`, on_delete=CASCADE |
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `owner` | ForeignKey | - | -> `auth_user` |
| `name` | CharField | - |  |
| `description` | TextField | blank |  |
| `category` | CharField | - |  |
| `rental_price_per_day` | DecimalField | - |  |
| `deposit` | DecimalField | null, blank |  |
| `location` | CharField | - |  |
| `state` | CharField | - |  |
| `available_from` | DateField | null, blank |  |
| `available_to` | DateField | null, blank |  |
| `status` | CharField | =Equipment.Status.AVAILABLE |  |
| `photo` | FileField | null, blank |  |

Indexes: `equipment_e_categor_a9a901_idx`, `equipment_e_state_87936f_idx`

### `Booking` -> table `equipment_booking`

Rental request against an Equipment. Approval enforces date-overlap

| field | type | flags | relation / note |
|---|---|---|---|
| `review` | OneToOneField | null | -> `equipment_equipmentreview`, on_delete=CASCADE |
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `equipment` | ForeignKey | - | -> `equipment_equipment` |
| `renter` | ForeignKey | - | -> `auth_user` |
| `start_date` | DateField | - |  |
| `end_date` | DateField | - |  |
| `quoted_total` | DecimalField | - |  |
| `status` | CharField | =Booking.Status.REQUESTED |  |
| `message` | TextField | blank |  |

Indexes: `equipment_b_equipme_4402cd_idx`

### `MaintenanceRecord` -> table `equipment_maintenancerecord`

A service or repair entry the equipment owner keeps for one machine.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `equipment` | ForeignKey | - | -> `equipment_equipment` |
| `performed_on` | DateField | - |  |
| `description` | TextField | - |  |
| `cost` | DecimalField | null, blank |  |
| `completed` | BooleanField | =True |  |

Indexes: `equipment_m_equipme_7867e0_idx`

### `EquipmentReview` -> table `equipment_equipmentreview`

One review per completed booking, written by the renter.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `booking` | OneToOneField | unique | -> `equipment_booking` |
| `equipment` | ForeignKey | - | -> `equipment_equipment` |
| `renter` | ForeignKey | - | -> `auth_user` |
| `owner` | ForeignKey | - | -> `auth_user` |
| `rating` | PositiveSmallIntegerField | - |  |
| `comment` | TextField | blank |  |
| `provider_reply` | TextField | blank |  |

Indexes: `equipment_e_equipme_cc5f57_idx`
Constraints: CheckConstraint `equipment_review_rating_1_5`


## `farm_finance` - 1 model(s)

### `Transaction` -> table `farm_finance_transaction`

One ledger line. Amount is ALWAYS strictly positive; the sign used in

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `farmer` | ForeignKey | - | -> `auth_user` |
| `farm` | ForeignKey | null, blank | -> `farms_farm` |
| `crop` | ForeignKey | null, blank | -> `crops_crop` |
| `type` | CharField | - |  |
| `category` | CharField | - |  |
| `amount` | DecimalField | - |  |
| `date` | DateField | - |  |
| `description` | CharField | blank |  |

Indexes: `txn_farmer_date_idx`, `txn_farm_type_idx`


## `schemes` - 1 model(s)

### `Scheme` -> table `schemes_scheme`

A verified government scheme record.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `name` | CharField | - |  |
| `short_code` | CharField | blank |  |
| `ministry` | CharField | blank |  |
| `category` | CharField | =Scheme.Category.OTHER |  |
| `description` | TextField | - |  |
| `eligibility` | TextField | blank |  |
| `benefits` | TextField | blank |  |
| `required_documents` | TextField | blank |  |
| `application_steps` | TextField | blank |  |
| `official_url` | CharField | - |  |
| `source_verified_on` | DateField | - |  |
| `state_scope` | CharField | ='all' |  |
| `is_active` | BooleanField | =True |  |

Indexes: `schemes_sch_categor_ea4df4_idx`, `schemes_sch_name_c3fb3a_idx`
Constraints: UniqueConstraint `unique_scheme_name`


## `learning` - 2 model(s)

### `Article` -> table `learning_article`

Extension-style agronomy article stored as markdown for the reader.

| field | type | flags | relation / note |
|---|---|---|---|
| `bookmarks` | ForeignKey | null | -> `learning_bookmark`, on_delete=CASCADE |
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `title` | CharField | - |  |
| `slug` | SlugField | blank, unique |  |
| `category` | CharField | =Article.Category.CROP_MANAGEMENT |  |
| `body_markdown` | TextField | - |  |
| `crop` | CharField | blank |  |
| `language` | CharField | =Article.Language.EN |  |
| `difficulty` | CharField | =Article.Difficulty.BEGINNER |  |
| `source_reference` | CharField | blank |  |
| `published` | BooleanField | =True |  |
| `author` | ForeignKey | null, blank | -> `auth_user` |
| `views` | PositiveIntegerField | =0 |  |

Indexes: `learning_ar_categor_846d26_idx`, `learning_ar_publish_436f91_idx`

### `Bookmark` -> table `learning_bookmark`

A farmer's saved article.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `user` | ForeignKey | - | -> `auth_user` |
| `article` | ForeignKey | - | -> `learning_article` |

Constraints: UniqueConstraint `unique_user_article_bookmark`


## `community` - 4 model(s)

### `Post` -> table `community_post`

A farmer community thread: question, showcase, price talk or pest alert.

| field | type | flags | relation / note |
|---|---|---|---|
| `likes` | ForeignKey | null | -> `community_like`, on_delete=CASCADE |
| `replies` | ForeignKey | null | -> `community_reply`, on_delete=CASCADE |
| `reports` | ForeignKey | null | -> `community_postreport`, on_delete=CASCADE |
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `author` | ForeignKey | - | -> `auth_user` |
| `title` | CharField | - |  |
| `content` | TextField | - |  |
| `category` | CharField | =Post.Category.GENERAL |  |
| `crop` | CharField | blank |  |
| `is_pinned` | BooleanField | =False |  |
| `is_removed` | BooleanField | =False |  |
| `views` | PositiveIntegerField | =0 |  |
| `likes_count` | PositiveIntegerField | =0 |  |

Indexes: `community_p_categor_763946_idx`, `community_p_author__5261da_idx`

### `Like` -> table `community_like`

Like(id, created_at, updated_at, user, post)

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `user` | ForeignKey | - | -> `auth_user` |
| `post` | ForeignKey | - | -> `community_post` |

Constraints: UniqueConstraint `unique_user_post_like`

### `Reply` -> table `community_reply`

Reply(id, created_at, updated_at, post, author, content, is_accepted_answer)

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `post` | ForeignKey | - | -> `community_post` |
| `author` | ForeignKey | - | -> `auth_user` |
| `content` | TextField | - |  |
| `is_accepted_answer` | BooleanField | =False |  |

### `PostReport` -> table `community_postreport`

A farmer's flag on a post; staff review the queue in the admin.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `post` | ForeignKey | - | -> `community_post` |
| `reporter` | ForeignKey | - | -> `auth_user` |
| `reason` | TextField | - |  |


## `consultations` - 3 model(s)

### `ExpertProfile` -> table `consultations_expertprofile`

Public-facing details for a verified expert, written by the expert themselves.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `user` | OneToOneField | unique | -> `auth_user` |
| `headline` | CharField | blank |  |
| `bio` | TextField | blank |  |
| `expertise` | CharField | blank |  |
| `languages` | CharField | blank, ='English' |  |
| `years_experience` | PositiveSmallIntegerField | =0 |  |
| `is_accepting_requests` | BooleanField | =True |  |
| `max_open_requests` | PositiveSmallIntegerField | =10 |  |

### `ExpertAvailability` -> table `consultations_expertavailability`

A weekly window an expert is willing to take consultations in.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `expert` | ForeignKey | - | -> `auth_user` |
| `weekday` | PositiveSmallIntegerField | - |  |
| `start_time` | TimeField | - |  |
| `end_time` | TimeField | - |  |
| `is_active` | BooleanField | =True |  |

Constraints: UniqueConstraint `unique_expert_availability_window`

### `ConsultationRequest` -> table `consultations_consultationrequest`

A farmer's request for a guided consultation, handled by the AgriSathi team.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `farmer` | ForeignKey | - | -> `auth_user` |
| `topic` | CharField | - |  |
| `description` | TextField | - |  |
| `preferred_date` | DateField | - |  |
| `slot` | CharField | =ConsultationRequest.Slot.MORNING |  |
| `contact_preference` | CharField | =ConsultationRequest.ContactPreference.IN_APP |  |
| `status` | CharField | =ConsultationRequest.Status.REQUESTED |  |
| `assigned_expert` | CharField | blank |  |
| `assigned_to` | ForeignKey | null, blank | -> `auth_user` |
| `farmer_notes` | TextField | blank |  |
| `attachment` | FileField | blank |  |
| `expert_feedback` | TextField | blank |  |

Indexes: `consultatio_farmer__704487_idx`, `consultatio_assigne_b1897d_idx`


## `notifications` - 1 model(s)

### `Notification` -> table `notifications_notification`

In-app notification. Extended by the notifications module build.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `user` | ForeignKey | - | -> `auth_user` |
| `title` | CharField | - |  |
| `message` | TextField | blank |  |
| `category` | CharField | =Notification.Category.GENERAL |  |
| `is_read` | BooleanField | =False |  |
| `link` | CharField | blank |  |
| `read_at` | DateTimeField | null, blank |  |

Indexes: `notificatio_user_id_427e4b_idx`


## `reports` - 1 model(s)

### `ReportRun` -> table `reports_reportrun`

Audit trail: one row per report the farmer generated.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `farmer` | ForeignKey | - | -> `auth_user` |
| `report_type` | CharField | - |  |
| `params` | JSONField | blank |  |
| `format` | CharField | - |  |
| `row_count` | PositiveIntegerField | =0 |  |
| `created_at` | DateTimeField | blank |  |

Indexes: `reporun_farmer_created_idx`


## `logistics` - 2 model(s)

### `Vehicle` -> table `logistics_vehicle`

Goods vehicle offered for hire by its owner.

| field | type | flags | relation / note |
|---|---|---|---|
| `transport_requests` | ForeignKey | null | -> `logistics_transportrequest`, on_delete=CASCADE |
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `owner` | ForeignKey | - | -> `auth_user` |
| `name` | CharField | - |  |
| `registration_no` | CharField | unique |  |
| `category` | CharField | - |  |
| `capacity_tonnes` | DecimalField | - |  |
| `rate_per_km` | DecimalField | - |  |
| `base_per_trip` | DecimalField | =Decimal('0.00') |  |
| `home_location` | CharField | - |  |
| `home_state` | CharField | - |  |
| `status` | CharField | =Vehicle.Status.AVAILABLE |  |
| `notes` | TextField | blank |  |

Indexes: `logistics_v_home_st_1e934e_idx`, `logistics_v_categor_2893e5_idx`

### `TransportRequest` -> table `logistics_transportrequest`

A trip requested against a Vehicle.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `requester` | ForeignKey | - | -> `auth_user` |
| `vehicle` | ForeignKey | - | -> `logistics_vehicle` |
| `farm` | ForeignKey | null, blank | -> `farms_farm` |
| `cargo` | CharField | - |  |
| `quantity_tonnes` | DecimalField | - |  |
| `pickup_location` | CharField | - |  |
| `drop_location` | CharField | - |  |
| `distance_km` | DecimalField | null, blank |  |
| `quoted_cost` | DecimalField | - |  |
| `pickup_date` | DateField | - |  |
| `delivery_by` | DateField | null, blank |  |
| `status` | CharField | =TransportRequest.Status.REQUESTED |  |
| `message` | TextField | blank |  |

Indexes: `logistics_t_vehicle_e53081_idx`, `logistics_t_request_859b75_idx`


## `warehouse` - 2 model(s)

### `StorageFacility` -> table `warehouse_storagefacility`

Godown / cold storage space a warehouse operator offers to farmers.

| field | type | flags | relation / note |
|---|---|---|---|
| `bookings` | ForeignKey | null | -> `warehouse_storagebooking`, on_delete=CASCADE |
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `owner` | ForeignKey | - | -> `auth_user` |
| `name` | CharField | - |  |
| `location` | CharField | - |  |
| `state` | CharField | - |  |
| `facility_type` | CharField | - |  |
| `capacity_tonnes` | DecimalField | - |  |
| `rate_per_tonne_day` | DecimalField | - |  |
| `power_backup_hours` | DecimalField | null, blank |  |
| `certification` | CharField | blank |  |
| `status` | CharField | =StorageFacility.Status.AVAILABLE |  |
| `description` | TextField | blank |  |

Indexes: `warehouse_s_state_b3d840_idx`, `warehouse_s_status_2b6af9_idx`

### `StorageBooking` -> table `warehouse_storagebooking`

One deposit of a farmer's produce against a StorageFacility.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `depositor` | ForeignKey | - | -> `auth_user` |
| `facility` | ForeignKey | - | -> `warehouse_storagefacility` |
| `commodity` | CharField | - |  |
| `quantity_tonnes` | DecimalField | - |  |
| `deposit_date` | DateField | - |  |
| `expected_release_date` | DateField | null, blank |  |
| `actual_release_date` | DateField | null, blank |  |
| `storage_days` | PositiveIntegerField | null, blank |  |
| `charges` | DecimalField | null, blank |  |
| `status` | CharField | =StorageBooking.Status.REQUESTED |  |
| `message` | TextField | blank |  |

Indexes: `warehouse_s_facilit_666023_idx`, `warehouse_s_deposit_31bd99_idx`


## `cooperatives` - 4 model(s)

### `Cooperative` -> table `cooperatives_cooperative`

One farmer producer organisation / cooperative society.

| field | type | flags | relation / note |
|---|---|---|---|
| `memberships` | ForeignKey | null | -> `cooperatives_cooperativemember`, on_delete=CASCADE |
| `bulk_purchases` | ForeignKey | null | -> `cooperatives_bulkpurchaserequest`, on_delete=CASCADE |
| `bulk_sales` | ForeignKey | null | -> `cooperatives_bulksalelisting`, on_delete=CASCADE |
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `name` | CharField | unique |  |
| `registration_no` | CharField | blank |  |
| `district` | CharField | - |  |
| `state` | CharField | - |  |
| `manager` | ForeignKey | - | -> `auth_user` |
| `contact_phone` | CharField | blank |  |
| `about` | TextField | blank |  |

Indexes: `cooperative_state_802a16_idx`

### `CooperativeMember` -> table `cooperatives_cooperativemember`

One farmer's membership of one society, and the manager's decision on it.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `cooperative` | ForeignKey | - | -> `cooperatives_cooperative` |
| `farmer` | ForeignKey | - | -> `auth_user` |
| `joined_on` | DateField | null, blank |  |
| `status` | CharField | =CooperativeMember.Status.PENDING |  |
| `note` | CharField | blank |  |

Indexes: `cooperative_coopera_8b38e8_idx`
Constraints: UniqueConstraint `one_membership_per_farmer_per_society`

### `BulkPurchaseRequest` -> table `cooperatives_bulkpurchaserequest`

A society's aggregated ask for farm inputs, raised by its manager.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `cooperative` | ForeignKey | - | -> `cooperatives_cooperative` |
| `created_by` | ForeignKey | - | -> `auth_user` |
| `title` | CharField | - |  |
| `input_type` | CharField | - |  |
| `quantity` | DecimalField | - |  |
| `unit` | CharField | - |  |
| `needed_by` | DateField | null, blank |  |
| `budget` | DecimalField | null, blank |  |
| `status` | CharField | =BulkPurchaseRequest.Status.OPEN |  |
| `notes` | TextField | blank |  |

Indexes: `cooperative_coopera_d18c3f_idx`

### `BulkSaleListing` -> table `cooperatives_bulksalelisting`

Bulk produce the society offers, in its own words.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `cooperative` | ForeignKey | - | -> `cooperatives_cooperative` |
| `created_by` | ForeignKey | - | -> `auth_user` |
| `crop_name` | CharField | - |  |
| `quantity_tonnes` | DecimalField | - |  |
| `price_per_quintal` | DecimalField | - |  |
| `available_from` | DateField | null, blank |  |
| `status` | CharField | =BulkSaleListing.Status.OPEN |  |
| `location` | CharField | blank |  |

Indexes: `cooperative_coopera_78eebc_idx`


## `field_operations` - 3 model(s)

### `FieldVisit` -> table `field_operations_fieldvisit`

One officer's visit to one farmer, optionally pinned to one of that farmer's farms.

| field | type | flags | relation / note |
|---|---|---|---|
| `observations` | ForeignKey | null | -> `field_operations_cropobservation`, on_delete=SET_NULL |
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `officer` | ForeignKey | - | -> `auth_user` |
| `farmer` | ForeignKey | - | -> `auth_user` |
| `farm` | ForeignKey | null, blank | -> `farms_farm` |
| `village` | CharField | - |  |
| `purpose` | CharField | - |  |
| `description` | TextField | blank |  |
| `scheduled_date` | DateField | - |  |
| `slot` | CharField | =FieldVisit.Slot.MORNING |  |
| `status` | CharField | =FieldVisit.Status.SCHEDULED |  |
| `completed_at` | DateTimeField | null, blank |  |
| `outcome` | TextField | blank |  |

Indexes: `field_opera_officer_b28108_idx`, `field_opera_farmer__8e09bb_idx`

### `CropObservation` -> table `field_operations_cropobservation`

What an officer recorded on the ground - a pest, a nutrient symptom, a water problem.

| field | type | flags | relation / note |
|---|---|---|---|
| `follow_ups` | ForeignKey | null | -> `field_operations_followuptask`, on_delete=SET_NULL |
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `visit` | ForeignKey | null, blank | -> `field_operations_fieldvisit` |
| `farm` | ForeignKey | - | -> `farms_farm` |
| `recorded_by` | ForeignKey | - | -> `auth_user` |
| `crop` | CharField | - |  |
| `observation_type` | CharField | - |  |
| `severity` | CharField | - |  |
| `notes` | TextField | blank |  |
| `observed_on` | DateField | - |  |
| `follow_up_required` | BooleanField | =False |  |

Indexes: `field_opera_farm_id_c516e4_idx`, `field_opera_observe_3270ef_idx`

### `FollowUpTask` -> table `field_operations_followuptask`

A task an officer owes a farmer: spray this, bring a soil sample, meet again.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `title` | CharField | - |  |
| `description` | TextField | blank |  |
| `farmer` | ForeignKey | - | -> `auth_user` |
| `farm` | ForeignKey | null, blank | -> `farms_farm` |
| `observation` | ForeignKey | null, blank | -> `field_operations_cropobservation` |
| `assigned_to` | ForeignKey | null, blank | -> `auth_user` |
| `due_date` | DateField | - |  |
| `status` | CharField | =FollowUpTask.Status.OPEN |  |
| `completed_at` | DateTimeField | null, blank |  |
| `cancellation_note` | TextField | blank |  |

Indexes: `field_opera_assigne_8e44c2_idx`, `field_opera_farmer__fb38b7_idx`


## `support` - 2 model(s)

### `Ticket` -> table `support_ticket`

One problem raised with AgriSathi, worked by the support queue.

| field | type | flags | relation / note |
|---|---|---|---|
| `messages` | ForeignKey | null | -> `support_ticketmessage`, on_delete=CASCADE |
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `code` | CharField | unique |  |
| `requester` | ForeignKey | - | -> `auth_user` |
| `assignee` | ForeignKey | null, blank | -> `auth_user` |
| `title` | CharField | - |  |
| `description` | TextField | - |  |
| `category` | CharField | =Ticket.Category.GENERAL |  |
| `channel` | CharField | =Ticket.Channel.WEB |  |
| `priority` | CharField | =Ticket.Priority.NORMAL |  |
| `status` | CharField | =Ticket.Status.OPEN |  |
| `reference` | CharField | blank |  |
| `farm` | ForeignKey | null, blank | -> `farms_farm` |
| `first_response_at` | DateTimeField | null, blank |  |
| `resolved_at` | DateTimeField | null, blank |  |
| `closed_at` | DateTimeField | null, blank |  |
| `resolution` | TextField | blank |  |
| `closing_note` | TextField | blank |  |

Indexes: `support_tic_status_71146b_idx`, `support_tic_request_be6989_idx`, `support_tic_assigne_d266e9_idx`

### `TicketMessage` -> table `support_ticketmessage`

One entry on a ticket's thread, from either side.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `ticket` | ForeignKey | - | -> `support_ticket` |
| `author` | ForeignKey | - | -> `auth_user` |
| `body` | TextField | - |  |
| `is_internal` | BooleanField | =False |  |

Indexes: `support_tic_ticket__0cd9bd_idx`


## `insurance` - 4 model(s)

### `InsurancePolicy` -> table `insurance_insurancepolicy`

One crop insurance cover a farmer holds with an insurer.

| field | type | flags | relation / note |
|---|---|---|---|
| `claims` | ForeignKey | null | -> `insurance_insuranceclaim`, on_delete=CASCADE |
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `farmer` | ForeignKey | - | -> `auth_user` |
| `scheme_name` | CharField | - |  |
| `insurer_name` | CharField | - |  |
| `policy_number` | CharField | - |  |
| `farm` | ForeignKey | null, blank | -> `farms_farm` |
| `crop_name` | CharField | - |  |
| `cover_type` | CharField | =InsurancePolicy.CoverType.AREA_BASED |  |
| `insured_area` | DecimalField | - |  |
| `area_unit` | CharField | =InsurancePolicy.AreaUnit.ACRE |  |
| `sum_insured` | DecimalField | - |  |
| `premium` | DecimalField | - |  |
| `start_date` | DateField | - |  |
| `end_date` | DateField | - |  |
| `status` | CharField | =InsurancePolicy.Status.ACTIVE |  |
| `notes` | TextField | blank |  |

Indexes: `insurance_i_farmer__bf3ee7_idx`, `insurance_i_end_dat_e10d38_idx`
Constraints: UniqueConstraint `unique_policy_number_per_farmer`

### `InsuranceClaim` -> table `insurance_insuranceclaim`

A loss a farmer reports against one of their own policies.

| field | type | flags | relation / note |
|---|---|---|---|
| `documents` | ForeignKey | null | -> `insurance_claimdocument`, on_delete=CASCADE |
| `events` | ForeignKey | null | -> `insurance_claimevent`, on_delete=CASCADE |
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `policy` | ForeignKey | - | -> `insurance_insurancepolicy` |
| `farmer` | ForeignKey | - | -> `auth_user` |
| `loss_type` | CharField | =InsuranceClaim.LossType.OTHER |  |
| `event_date` | DateField | - |  |
| `estimated_loss` | DecimalField | - |  |
| `affected_area` | DecimalField | null, blank |  |
| `description` | TextField | - |  |
| `insurer_reference` | CharField | blank |  |
| `next_action` | CharField | blank |  |
| `next_action_due` | DateField | null, blank |  |
| `status` | CharField | =InsuranceClaim.Status.DRAFT |  |
| `settlement_amount` | DecimalField | null, blank |  |
| `decision_notes` | TextField | blank |  |
| `submitted_at` | DateTimeField | null, blank |  |
| `decided_at` | DateTimeField | null, blank |  |
| `closed_at` | DateTimeField | null, blank |  |

Indexes: `insurance_i_farmer__d3f3e3_idx`, `insurance_i_policy__932343_idx`

### `ClaimDocument` -> table `insurance_claimdocument`

A photo, scan or PDF a farmer attaches to a claim as evidence.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `claim` | ForeignKey | - | -> `insurance_insuranceclaim` |
| `file` | FileField | - |  |
| `label` | CharField | blank |  |
| `uploaded_by` | ForeignKey | null | -> `auth_user` |

Indexes: `insurance_c_claim_i_0ac488_idx`

### `ClaimEvent` -> table `insurance_claimevent`

The audit trail of a claim: who moved it, from what to what, and the note they gave.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `claim` | ForeignKey | - | -> `insurance_insuranceclaim` |
| `actor` | ForeignKey | null, blank | -> `auth_user` |
| `note` | TextField | blank |  |
| `from_status` | CharField | blank |  |
| `to_status` | CharField | - |  |
| `created_at` | DateTimeField | blank |  |

Indexes: `insurance_c_claim_i_4bab15_idx`


## `traceability` - 3 model(s)

### `ProduceBatch` -> table `traceability_producebatch`

One real harvest lot a farmer keeps a traceable record for.

| field | type | flags | relation / note |
|---|---|---|---|
| `events` | ForeignKey | null | -> `traceability_batchevent`, on_delete=CASCADE |
| `scans` | ForeignKey | null | -> `traceability_batchscan`, on_delete=CASCADE |
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `farmer` | ForeignKey | - | -> `auth_user` |
| `farm` | ForeignKey | null, blank | -> `farms_farm` |
| `crop_name` | CharField | - |  |
| `variety` | CharField | blank |  |
| `quantity_quintal` | DecimalField | - |  |
| `harvest_date` | DateField | - |  |
| `grade` | CharField | =ProduceBatch.Grade.UNGRADED |  |
| `moisture_percent` | DecimalField | null, blank |  |
| `packaging` | CharField | blank |  |
| `status` | CharField | =ProduceBatch.Status.DRAFT |  |
| `public_code` | CharField | unique |  |
| `published_at` | DateTimeField | null, blank |  |
| `listing` | ForeignKey | null, blank | -> `marketplace_producelisting` |
| `share_location` | BooleanField | =False |  |
| `share_contact` | BooleanField | =False |  |
| `notes` | TextField | blank |  |

Indexes: `traceabilit_farmer__cec967_idx`, `traceabilit_status_6f8682_idx`

### `BatchEvent` -> table `traceability_batchevent`

One stage on a lot's journey, entered by the farmer who owns the lot.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `batch` | ForeignKey | - | -> `traceability_producebatch` |
| `stage` | CharField | - |  |
| `occurred_on` | DateField | - |  |
| `label` | CharField | blank |  |
| `note` | TextField | blank |  |
| `recorded_by` | ForeignKey | null, blank | -> `auth_user` |
| `verified_by` | ForeignKey | null, blank | -> `auth_user` |
| `verified_at` | DateTimeField | null, blank |  |
| `verification_note` | CharField | blank |  |

Indexes: `traceabilit_batch_i_7b89bd_idx`

### `BatchScan` -> table `traceability_batchscan`

One look at a public lot.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `batch` | ForeignKey | - | -> `traceability_producebatch` |
| `user` | ForeignKey | null, blank | -> `auth_user` |
| `created_at` | DateTimeField | blank |  |

Indexes: `traceabilit_batch_i_910449_idx`


## `planning` - 3 model(s)

### `SeasonPlan` -> table `planning_seasonplan`

One farmer's plan for one crop on one farm, plus its persisted projection.

| field | type | flags | relation / note |
|---|---|---|---|
| `harvest_entries` | ForeignKey | null | -> `planning_harvestentry`, on_delete=CASCADE |
| `risk_flags` | ForeignKey | null | -> `planning_riskflag`, on_delete=CASCADE |
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `farmer` | ForeignKey | - | -> `auth_user` |
| `farm` | ForeignKey | - | -> `farms_farm` |
| `crop_name` | CharField | - |  |
| `variety` | CharField | blank |  |
| `season` | CharField | =SeasonPlan.Season.KHARIF |  |
| `area_hectares` | DecimalField | - |  |
| `sown_date` | DateField | null, blank |  |
| `expected_harvest_date` | DateField | null, blank |  |
| `assumed_yield_q_per_ha` | DecimalField | - |  |
| `budget_cost` | DecimalField | null, blank |  |
| `expected_price_per_quintal` | DecimalField | null, blank |  |
| `status` | CharField | =SeasonPlan.Status.DRAFT |  |
| `notes` | TextField | blank |  |
| `projected_total_q` | DecimalField | null, blank |  |
| `projected_low_q` | DecimalField | null, blank |  |
| `projected_high_q` | DecimalField | null, blank |  |
| `projected_cost` | DecimalField | null, blank |  |
| `projected_revenue` | DecimalField | null, blank |  |
| `projected_margin` | DecimalField | null, blank |  |
| `basis` | CharField | blank |  |
| `confidence` | CharField | blank |  |
| `assumptions` | JSONField | blank |  |
| `projection_notes` | JSONField | blank |  |
| `projection_reason` | TextField | blank |  |
| `history_count` | PositiveIntegerField | =0 |  |
| `computed_at` | DateTimeField | null, blank |  |

Indexes: `planning_se_farmer__3f5391_idx`, `planning_se_farm_id_3728fc_idx`

### `HarvestEntry` -> table `planning_harvestentry`

One recorded harvest against a plan - genuinely new data, entered by the farmer.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `plan` | ForeignKey | - | -> `planning_seasonplan` |
| `recorded_on` | DateField | - |  |
| `quantity_quintal` | DecimalField | - |  |
| `moisture_percent` | DecimalField | null, blank |  |
| `sold_price_per_quintal` | DecimalField | null, blank |  |
| `buyer_name` | CharField | blank |  |
| `note` | TextField | blank |  |
| `created_at` | DateTimeField | blank |  |

Indexes: `planning_ha_plan_id_ebdc5a_idx`

### `RiskFlag` -> table `planning_riskflag`

A risk the planner raised from a real row in another app - never invented.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `plan` | ForeignKey | null, blank | -> `planning_seasonplan` |
| `farm` | ForeignKey | null, blank | -> `farms_farm` |
| `category` | CharField | - |  |
| `severity` | CharField | =RiskFlag.Severity.INFO |  |
| `title` | CharField | - |  |
| `detail` | TextField | blank |  |
| `source` | CharField | - |  |
| `detected_on` | DateField | - |  |
| `status` | CharField | =RiskFlag.Status.OPEN |  |
| `resolved_note` | TextField | blank |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |

Indexes: `planning_ri_plan_id_c69d53_idx`, `planning_ri_farm_id_2dd590_idx`, `planning_ri_source_a19ffe_idx`


## `copilot` - 1 model(s)

### `CopilotBrief` -> table `copilot_copilotbrief`

A saved snapshot of one daily brief, owned by the farmer who saved it.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `farmer` | ForeignKey | - | -> `auth_user` |
| `farm` | ForeignKey | null, blank | -> `farms_farm` |
| `generated_at` | DateTimeField | - |  |
| `mode` | CharField | =CopilotBrief.Mode.RULES |  |
| `model_label` | CharField | blank |  |
| `headline` | CharField | blank |  |
| `sections` | JSONField | blank |  |
| `source_counts` | JSONField | blank |  |

Indexes: `copilot_cop_farmer__e622d5_idx`


## `action_planner` - 1 model(s)

### `FarmAction` -> table `action_planner_farmaction`

One prioritised recommendation, its decision, the task it became, its outcome.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `farmer` | ForeignKey | - | -> `auth_user` |
| `farm` | ForeignKey | - | -> `farms_farm` |
| `crop` | ForeignKey | null, blank | -> `crops_crop` |
| `rule_key` | CharField | - |  |
| `rule_version` | CharField | blank |  |
| `title` | CharField | - |  |
| `reason` | TextField | blank |  |
| `detail` | TextField | blank |  |
| `supporting_data` | JSONField | blank |  |
| `source_tables` | JSONField | blank |  |
| `link` | CharField | blank |  |
| `priority` | CharField | =FarmAction.Priority.MEDIUM |  |
| `priority_rank` | PositiveSmallIntegerField | =1 |  |
| `suggested_date` | DateField | null, blank |  |
| `timing_note` | TextField | blank |  |
| `task_type` | CharField | blank |  |
| `currency` | CharField | ='INR' |  |
| `cost_min` | DecimalField | null, blank |  |
| `cost_max` | DecimalField | null, blank |  |
| `cost_basis` | CharField | blank |  |
| `cost_unavailable_reason` | TextField | blank |  |
| `method` | CharField | =FarmAction.Method.RULES |  |
| `method_label` | CharField | blank |  |
| `confidence` | CharField | =FarmAction.Confidence.MEDIUM |  |
| `confidence_reason` | TextField | blank |  |
| `data_as_of` | DateTimeField | null, blank |  |
| `is_stale` | BooleanField | =False |  |
| `staleness_note` | CharField | blank |  |
| `warning` | TextField | blank |  |
| `status` | CharField | =FarmAction.Status.PENDING |  |
| `decided_at` | DateTimeField | null, blank |  |
| `decision_note` | TextField | blank |  |
| `scheduled_for` | DateField | null, blank |  |
| `task` | OneToOneField | null, blank, unique | -> `calendar_tasks_farmtask` |
| `outcome` | CharField | null, blank |  |
| `outcome_note` | TextField | blank |  |
| `outcome_recorded_at` | DateTimeField | null, blank |  |
| `outcome_context` | TextField | blank |  |
| `generated_at` | DateTimeField | - |  |

Indexes: `action_plan_farmer__a979b2_idx`, `action_plan_farm_id_53fc57_idx`


## `offline` - 2 model(s)

### `SyncBatch` -> table `offline_syncbatch`

One offline queue as the server sees it. Status is derived from its mutations.

| field | type | flags | relation / note |
|---|---|---|---|
| `mutations` | ForeignKey | null | -> `offline_syncmutation`, on_delete=CASCADE |
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `user` | ForeignKey | - | -> `auth_user` |
| `client_batch_id` | CharField | - |  |
| `device_label` | CharField | blank |  |
| `mutation_count` | PositiveIntegerField | =0 |  |
| `applied_count` | PositiveIntegerField | =0 |  |
| `failed_count` | PositiveIntegerField | =0 |  |
| `status` | CharField | =SyncBatch.Status.REGISTERED |  |
| `requested_at` | DateTimeField | - |  |
| `completed_at` | DateTimeField | null, blank |  |

Indexes: `offline_syn_user_id_6afd06_idx`
Constraints: UniqueConstraint `unique_client_batch_per_user`

### `SyncMutation` -> table `offline_syncmutation`

One queued API call and the outcome of replaying it.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `user` | ForeignKey | - | -> `auth_user` |
| `batch` | ForeignKey | - | -> `offline_syncbatch` |
| `client_mutation_id` | CharField | - |  |
| `method` | CharField | - |  |
| `path` | CharField | - |  |
| `resource` | CharField | blank |  |
| `payload` | JSONField | blank |  |
| `result_status` | PositiveIntegerField | null, blank |  |
| `result_ref` | CharField | blank |  |
| `error` | CharField | blank |  |
| `applied_at` | DateTimeField | null, blank |  |

Indexes: `offline_syn_batch_i_123afc_idx`, `offline_syn_user_id_86eb0f_idx`
Constraints: UniqueConstraint `unique_client_mutation_per_user`


## `audit` - 1 model(s)

### `AuditEvent` -> table `audit_auditevent`

One privileged or sensitive action, recorded at the moment it happened.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `actor` | ForeignKey | null, blank | -> `auth_user` |
| `actor_label` | CharField | blank |  |
| `target` | ForeignKey | null, blank | -> `auth_user` |
| `target_label` | CharField | blank |  |
| `action` | CharField | - |  |
| `workspace` | CharField | blank |  |
| `via` | CharField | =AuditEvent.Via.API |  |
| `detail` | JSONField | blank |  |
| `origin_hash` | CharField | blank |  |

Indexes: `audit_audit_action_0c0ad1_idx`, `audit_audit_actor_i_58da28_idx`, `audit_audit_target__77d4f2_idx`


## `adminpanel` - 1 model(s)

### `VerificationDecision` -> table `adminpanel_verificationdecision`

One credential decision on a workspace grant, with the reason given.

| field | type | flags | relation / note |
|---|---|---|---|
| `id` | BigAutoField | PK, blank, unique |  |
| `created_at` | DateTimeField | blank |  |
| `updated_at` | DateTimeField | blank |  |
| `grant` | ForeignKey | null, blank | -> `accounts_userrole` |
| `role_snapshot` | CharField | blank |  |
| `username_snapshot` | CharField | blank |  |
| `decision` | CharField | - |  |
| `reason` | TextField | blank |  |
| `expires_on` | DateField | null, blank |  |
| `decided_by` | ForeignKey | null, blank | -> `auth_user` |
| `decided_by_label` | CharField | blank |  |

Indexes: `adminpanel__decisio_af6233_idx`, `adminpanel__role_sn_5fccc0_idx`

---

Totals: **70 models**, **919 persisted fields**.
